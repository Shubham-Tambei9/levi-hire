import { Suspense } from "react";
import type { Metadata } from "next";
import { ShareReport } from "@/components/ShareReport";
import { Spinner } from "@/components/ui";

type Params = Promise<{ token: string }>;
type Search = Promise<{ [key: string]: string | string[] | undefined }>;

export const metadata: Metadata = {
  title: "Shortlist report · Levi Hire",
  robots: { index: false, follow: false }, // private links must never be indexed
};

export default function SharePage({ params, searchParams }: { params: Params; searchParams: Search }) {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center gap-2 py-32 text-muted">
          <Spinner /> Loading report…
        </div>
      }
    >
      <ShareLoader params={params} searchParams={searchParams} />
    </Suspense>
  );
}

async function ShareLoader({ params, searchParams }: { params: Params; searchParams: Search }) {
  const [{ token }, search] = await Promise.all([params, searchParams]);
  return <ShareReport key={token} token={token} autoPrint={search.print === "1"} />;
}
