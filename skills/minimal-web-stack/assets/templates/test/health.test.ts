import {it,expect} from "vitest";
import {GET} from "@/app/api/health/route";
it("answers the deployment probe",async()=>{
  const res=await GET();
  expect(res.status).toBe(200);
  expect(await res.json()).toEqual({ok:true});
});
