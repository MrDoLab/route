import { notFound } from "next/navigation";
import { connection } from "next/server";
import { AgentDemo } from "@/components/agent-demo";
import { getSupabaseConfig } from "@/lib/supabase/config";
import "./agent-demo.css";

export default async function AgentDemoPage() {
  await connection();
  if ((process.env.ROUTE_AGENT_DEMO_TOKEN ?? "").length < 32) notFound();
  return <AgentDemo localImportEnabled={!getSupabaseConfig()}/>;
}
