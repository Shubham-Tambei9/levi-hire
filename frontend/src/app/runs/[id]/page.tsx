import { Suspense } from "react";
import { RunView } from "@/components/RunView";
import { Spinner } from "@/components/ui";

type Params = Promise<{ id: string }>;

// Next 16 streams dynamic params, so they are read inside a Suspense boundary.
export default function RunPage({ params }: { params: Params }) {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center gap-2 py-32 text-slate-500">
          <Spinner /> Loading search…
        </div>
      }
    >
      <RunLoader params={params} />
    </Suspense>
  );
}

async function RunLoader({ params }: { params: Params }) {
  const { id } = await params;
  return <RunView key={id} id={id} />;
}
