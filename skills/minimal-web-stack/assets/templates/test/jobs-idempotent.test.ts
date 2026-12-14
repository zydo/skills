import { randomUUID } from "node:crypto";
import {it,expect} from "vitest";
import {pool} from "@/lib/db";
import {handleExampleJob} from "@/modules/_example/jobs";
it("records a business effect exactly once across retries",async()=>{
 const data={thingId:randomUUID(),orgId:randomUUID()};
 try {
  for(let i=0;i<2;i++){
    await handleExampleJob(data);
    const result=await pool.query("select * from example_receipts where thing_id=$1",[data.thingId]);
    expect(result.rowCount).toBe(1);
  }
 } finally {await pool.query("delete from example_receipts where thing_id=$1",[data.thingId]);}
});
