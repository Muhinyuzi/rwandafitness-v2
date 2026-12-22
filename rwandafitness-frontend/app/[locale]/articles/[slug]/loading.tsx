export default function LoadingArticle() {
    return (
      <main
        className="min-h-screen bg-[#F3FAF6] px-4 py-8 sm:px-6"
        aria-busy="true"
      >
        <div className="mx-auto max-w-4xl animate-pulse">

          <div className="mb-6 h-4 w-32 rounded bg-emerald-100" />

          <div className="space-y-4 pb-6">
            <div className="h-7 w-28 rounded-full bg-emerald-100" />

            <div className="h-10 w-full rounded bg-emerald-100" />

            <div className="h-5 w-52 rounded bg-emerald-100" />
          </div>

          <div className="rounded-2xl border border-emerald-100 bg-white p-5 sm:p-8">
            <div className="grid gap-6 md:grid-cols-[280px_1fr]">

              <div className="mx-auto h-[300px] w-full max-w-[280px] rounded-xl bg-emerald-100" />

              <div className="space-y-5">
                <div className="h-7 w-full rounded bg-emerald-100" />
                <div className="h-7 w-3/4 rounded bg-emerald-50" />
                <div className="h-4 w-full rounded bg-emerald-50" />
                <div className="h-4 w-full rounded bg-emerald-50" />
                <div className="h-4 w-4/5 rounded bg-emerald-50" />
                <div className="h-24 rounded bg-emerald-50" />
              </div>

            </div>
          </div>

        </div>
      </main>
    );
}
