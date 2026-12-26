import AIResearchClient from "@/components/ai-research-client";

type PageProps = {
  searchParams: Promise<{ symbol?: string }>;
};

export default async function AIResearchPage({ searchParams }: PageProps) {
  const params = await searchParams;
  return <AIResearchClient initialSymbol={params.symbol ?? ""} />;
}
