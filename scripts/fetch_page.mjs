// Public HTTP fetch only; no browser automation or remote code execution.
import fs from "node:fs";
const [url,bodyPath,headersPath]=process.argv.slice(2);
try{
  const response=await fetch(url,{signal:AbortSignal.timeout(25000),headers:{"User-Agent":"AcademicDeadlineTracker/1.0"}});
  const length=Number(response.headers.get("content-length")||0);
  if(length>8_000_000)throw Error("Response exceeds 8 MB");
  const chunks=[];let bytes=0;
  for await(const chunk of response.body){bytes+=chunk.length;if(bytes>8_000_000)throw Error("Response exceeds 8 MB");chunks.push(chunk);}
  fs.writeFileSync(bodyPath,Buffer.concat(chunks));
  const allowed=["content-type","access-control-allow-origin","x-frame-options","content-security-policy","last-modified","cache-control"];
  fs.writeFileSync(headersPath,[`HTTP/1.1 ${response.status}`,...[...response.headers].filter(([key])=>allowed.includes(key)).map(([key,value])=>`${key}: ${value}`)].join("\n"));
  process.stdout.write(`${response.status}\n${response.url}`);
}catch(error){process.stderr.write(String(error.message));process.exitCode=1;}
