import { useEffect, useRef, useState } from "react";

export interface ExportReportButtonProps {
  reportName: string;
  requestExport: (reportName: string) => Promise<string>;
  saveFile: (name: string, content: string) => void;
}

export function ExportReportButton({ reportName, requestExport, saveFile }: ExportReportButtonProps) {
  const isOnPage = useRef(true);
  const [hasFailed, setHasFailed] = useState(false);

  useEffect(() => {
    isOnPage.current = true;
    return () => {
      isOnPage.current = false;
    };
  }, []);

  const exportReport = async () => {
    try {
      const content = await requestExport(reportName);
      if (isOnPage.current) saveFile(`${reportName}.csv`, content);
    } catch {
      setHasFailed(true);
    }
  };

  return (
    <>
      <button onClick={exportReport}>Export report</button>
      {hasFailed && <p role="alert">The export failed. Try again.</p>}
    </>
  );
}
