export function Placeholder({ title }: { title: string }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-slate-500">
      <p className="font-semibold">{title}</p>
      <p className="mt-1 text-sm">Bu ekran sırada — henüz geliştirilmedi.</p>
    </div>
  );
}
