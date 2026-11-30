const fs=require('node:fs'),assert=require('node:assert/strict');const h=fs.readFileSync('index.html','utf8');
const extract=n=>h.slice(h.indexOf(n)).split('\n')[0];
const points=new Function(extract('function rankedCampaignPoints(')+';return rankedCampaignPoints')();
assert.deepEqual([1,10,11,20,21,30,31,40,41,50].map(points),[5,5,10,10,15,15,20,20,25,25]);
assert.equal(Array.from({length:50},(_,i)=>points(i+1)).reduce((a,b)=>a+b),750);
assert.equal(points(0),0);assert.equal(points(51),0);
assert(h.includes("campaignLevel:state.rankedCampaignLevel"));assert(h.includes("secureOpen(!!state.rankedCampaignLevel)"));
assert(h.includes("function queueBotResult(s,w){return;}"));assert(h.includes("function flushBotResults(){return Promise.resolve(false)}"));
console.log('PASS: ranked campaign points and offline result exclusion');
