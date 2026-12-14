import {randomUUID} from "node:crypto";
import {it,expect} from "vitest";
import {getThing} from "@/modules/_example/service";
import {pool} from "@/lib/db";
it("allows the owner and denies a different tenant for the same existing row",async()=>{
 const ctx={orgId:randomUUID(),userId:randomUUID(),role:"member" as const};
 const id=randomUUID();
 await pool.query("insert into example_things(id,org_id,title,price_minor,currency) values ($1,$2,'test',1,'USD')",[id,ctx.orgId]);
 try {
  expect(await getThing(ctx,id)).toMatchObject({id});
  expect(await getThing({...ctx,orgId:randomUUID()},id)).toBeUndefined();
 } finally{await pool.query("delete from example_things where id=$1",[id]);}
});
