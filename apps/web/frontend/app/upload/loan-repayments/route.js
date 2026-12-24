import { proxyUploadRequest } from "@/lib/upload-route";

export async function POST(request) {
  return proxyUploadRequest(request, {
    backendPath: "/ingest/configured-csv",
    failureCode: "loan-upload-failed",
    fields: {
      upload_path: "/upload/loan-repayments"
    }
  });
}
