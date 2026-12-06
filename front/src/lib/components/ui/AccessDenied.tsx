import { H1 } from "@/lib/components/ui/Headings";

export default function AccessDenied({ message }: { message: string }) {
  return (
    <section
      className="px-6 py-8 md:px-10"
      role="alert"
      aria-labelledby="access-denied-heading"
    >
      <H1 id="access-denied-heading">Access denied</H1>
      <p className="mt-2 text-stone-600 dark:text-stone-300">{message}</p>
    </section>
  );
}
