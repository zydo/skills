process.env.APP_ROLE = "worker";
process.env.DB_POOL_MAX ??= "5";
async function boot(){
  const {validateEnv}=await import("./lib/env");
  validateEnv(process.env);
  await import("./worker-main");
}
boot().catch(err=>{console.error(err);process.exit(1);});
