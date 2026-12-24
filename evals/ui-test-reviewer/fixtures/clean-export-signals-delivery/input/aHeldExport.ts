export function aHeldExport() {
  let release: (content: string) => void = () => {};
  const answer = new Promise<string>((resolve) => {
    release = resolve;
  });

  return {
    requestExport: () => answer,
    /** Resolves once the answer has reached the component. */
    deliver: async (content: string) => {
      release(content);
      await answer;
    },
  };
}
