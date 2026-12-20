"""Atomic application snapshots shared by the local and Lambda entry points."""

import json
import sqlite3
from contextlib import closing


class StoreUnavailable(Exception):
    pass


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


class SQLiteStore:
    def __init__(self, path, initial, partition="replay"):
        self.path = path
        self.partition = partition
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS snapshot (id TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute("INSERT OR IGNORE INTO snapshot VALUES (?, ?)", (partition, encode(initial)))

    def transact(self, operation):
        try:
            with closing(sqlite3.connect(self.path, timeout=10)) as connection, connection:
                connection.execute("BEGIN IMMEDIATE")
                before = connection.execute(
                    "SELECT value FROM snapshot WHERE id = ?", (self.partition,)
                ).fetchone()[0]
                state = json.loads(before)
                result = operation(state)
                after = encode(state)
                if after != before:
                    connection.execute(
                        "UPDATE snapshot SET value = ? WHERE id = ?", (after, self.partition)
                    )
                return result
        except sqlite3.Error as error:
            raise StoreUnavailable from error


class DynamoStore:
    def __init__(self, table, key, initial):
        self.table = table
        self.key = {"id": key}
        self.initial = encode(initial)

    def transact(self, operation):
        from botocore.exceptions import BotoCoreError, ClientError

        for _ in range(4):
            try:
                item = self.table.get_item(Key=self.key, ConsistentRead=True).get("Item")
                before = self.initial if item is None else item["value"]
                state = json.loads(before)
                result = operation(state)
                after = encode(state)
                if after == before:
                    return result
                if len(after.encode("utf-8")) > 375_000:
                    raise StoreUnavailable
                record = dict(self.key, version=1, value=after)
                if item is None:
                    self.table.put_item(Item=record, ConditionExpression="attribute_not_exists(id)")
                else:
                    record["version"] = item["version"] + 1
                    self.table.put_item(
                        Item=record,
                        ConditionExpression="#version = :previous",
                        ExpressionAttributeNames={"#version": "version"},
                        ExpressionAttributeValues={":previous": item["version"]},
                    )
                return result
            except ClientError as error:
                if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
                    raise StoreUnavailable from error
            except BotoCoreError as error:
                raise StoreUnavailable from error
        raise StoreUnavailable
