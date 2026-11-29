const originAllowed = "https://klasniiyparen.github.io";
const actions = new Set(["status","create","match","join","state","ready","fire","leave","profile","profile-create","profile-update","profile-login","profile-password","profile-logout","bot-result","leaderboard","career-get","career-save","social","friend-add","friend-accept","friend-remove","invite-send","invite-dismiss","profile-custom","profile-recovery-code","profile-recover","history","presence","announcements","rematch"]);
Deno.serve(async (req: Request) => {
  const origin = req.headers.get("origin");
  const headers = {"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","Access-Control-Allow-Origin":originAllowed,"Vary":"Origin","Access-Control-Allow-Methods":"POST, OPTIONS, GET","Access-Control-Allow-Headers":"content-type, apikey, authorization","Access-Control-Max-Age":"600"};
  const reply = (data: unknown,status=200) => new Response(JSON.stringify(data),{status,headers});
  if (origin && origin!==originAllowed) return reply({error:"Недопустимый источник запроса."},403);
  if (req.method==="OPTIONS") return new Response(null,{status:204,headers});
  let action:string,d:Record<string,unknown>;
  try {
    if(req.method==="GET"){action="status";d={};}
    else if(req.method==="POST"){
      const len=Number(req.headers.get("content-length")||0);
      if(len>8192)return reply({error:"Слишком большой запрос."},413);
      const reader=req.body?.getReader(); if(!reader)return reply({error:"Пустой запрос."},400);
      const decoder=new TextDecoder();let raw="",total=0;
      while(true){const {value,done}=await reader.read();if(done)break;total+=value.byteLength;if(total>8192){await reader.cancel();return reply({error:"Слишком большой запрос."},413);}raw+=decoder.decode(value,{stream:true});}raw+=decoder.decode();
      const obj=JSON.parse(raw);action=obj.action;d=obj.payload;
      if(typeof action!=="string"||!actions.has(action)||!d||typeof d!=="object"||Array.isArray(d))return reply({error:"Некорректный запрос."},400);
    } else return reply({error:"Метод не поддерживается."},405);
  }catch{return reply({error:"Некорректный запрос."},400);}
  const url=Deno.env.get("SUPABASE_URL"),secret=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if(!url||!secret)return reply({error:"Сервер временно недоступен."},503);
  try{
    const resp=await fetch(url+"/rest/v1/rpc/naval_api",{method:"POST",headers:{"Content-Type":"application/json","apikey":secret,"Authorization":"Bearer "+secret},body:JSON.stringify({action,d}),signal:AbortSignal.timeout(10000)});
    const data=await resp.json();
    if(!resp.ok){
      if(data.code==="P0001")return reply({error:data.message},400);
      console.error("Database API failure",data.code,resp.status);
      return reply({error:"База временно недоступна. Повторите попытку."},503);
    }
    return reply(data,data?.error?(String(data.error).startsWith("Слишком много")?429:400):200);
  }catch{return reply({error:"Связь с базой временно прервана. Повторите попытку."},503);}
});