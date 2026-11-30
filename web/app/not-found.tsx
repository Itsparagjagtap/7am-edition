import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-md py-20 text-center">
      <p className="font-serif text-[28px] font-bold text-ink">Page not found</p>
      <p className="mt-2 text-muted">This page isn&apos;t in today&apos;s edition.</p>
      <Link href="/" className="mt-6 inline-block rounded-full bg-ink px-5 py-2.5 font-semibold text-bg">
        Go to today&apos;s edition
      </Link>
    </div>
  );
}
