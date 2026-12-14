import {it,expect,vi} from "vitest";
import {handleEmailJob} from "@/lib/email";
it("reuses the provider idempotency key on retry",async()=>{
 const send=vi.fn(async (_url:string,init:RequestInit)=>new Headers(init.headers).get("Idempotency-Key")==="event-1"?new Response():new Response(null,{status:400}));
 vi.stubGlobal("fetch",send);
 try {
  for(let i=0;i<2;i++)await handleEmailJob({to:"test@example.com",html:"test",subject:"test",dedupeKey:"event-1"});
  expect(send).toHaveBeenCalledTimes(2);
 }finally{vi.unstubAllGlobals();}
});
