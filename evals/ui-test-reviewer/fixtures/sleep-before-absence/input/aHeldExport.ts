export function aHeldExport() {
  let release: (content: string) => void = () => {};
  const answer = new Promise<string>((resolve) => {
    release = resolve;
  });

  return {
    requestExport: () => answer,
    release: (content: string) => release(content),
  };
}
