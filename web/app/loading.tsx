import { SkeletonGrid } from "@/components/StoryCard";

export default function Loading() {
  return (
    <div>
      <div className="mb-6 border-b border-line pb-6" aria-hidden="true">
        <div className="h-3 w-40 animate-pulse rounded bg-chip" />
        <div className="mt-3 h-8 w-72 animate-pulse rounded bg-chip" />
        <div className="mt-3 h-3.5 w-56 animate-pulse rounded bg-chip" />
      </div>
      <SkeletonGrid count={6} />
    </div>
  );
}
