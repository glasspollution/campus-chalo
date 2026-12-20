import {KokoroTTS} from 'kokoro-js';
import fs from 'node:fs';
process.chdir(import.meta.dirname);
const voice=await KokoroTTS.from_pretrained("onnx-community/Kokoro-82M-v1.0-ONNX",{dtype:"q8",device:"cpu"});
for(let [i,[a,b,line]] of [...JSON.parse(fs.readFileSync("lines.json")),...JSON.parse(fs.readFileSync("aws-lines.json"))].entries()){
 let out='build/'+i+'.wav';if(fs.existsSync(out))continue;
 let s=line.replaceAll('Aarav','Aaruv').replaceAll('Chalo','Chuh low').replaceAll('Patna','Put naa').replaceAll('Meera','Meera');
 let speech=await voice.generate(s.replace('DynamoDB','Dynamo D B').replace('API Gateway','A P I Gateway').replace('AWS','A W S'),{voice:"af_heart",speed:i>=30?1.1:1.01});
 await speech.save(out);console.log(i,speech.audio.length/24000);
}
