import {pool} from "./db";
export async function checkDatabase(timeoutMs = 1000) {
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    return await Promise.race([
      pool.query("SELECT 1").then(()=>true),
      new Promise<boolean>(resolve=>{timer=setTimeout(()=>resolve(false),timeoutMs);}),
    ]);
  } catch {return false;} finally {clearTimeout(timer);}
}
