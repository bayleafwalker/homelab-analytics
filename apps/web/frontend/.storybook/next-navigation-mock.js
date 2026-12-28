// Storybook has no Next.js router, and the real module expects Next's own build.
// Stories hand their own callbacks to components that would refresh the page.

const router = {
  push() {},
  replace() {},
  refresh() {},
  back() {},
  forward() {},
  prefetch() {},
};

export const useRouter = () => router;
