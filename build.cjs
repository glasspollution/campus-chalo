// Only browser assets and the example timetable belong in the public directory.
const fs = require('node:fs');
fs.cpSync('web','public/web',{recursive:true,filter:p=>!/(\.py$|campus\.png|illustrations\.html|__pycache__)/.test(p)});
const html=fs.readFileSync('web/index.html','utf8').replace('<html lang="en">','<html lang="en" data-replay="hosted">');
for(const dest of ['public/index.html','public/web/index.html']) fs.writeFileSync(dest,html);
fs.mkdirSync('public/fixtures',{recursive:true});
fs.copyFileSync('fixtures/schedule.csv','public/fixtures/schedule.csv');
