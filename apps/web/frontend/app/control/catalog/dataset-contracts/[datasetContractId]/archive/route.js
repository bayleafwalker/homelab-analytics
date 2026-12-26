// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ datasetContractId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest(
    "patch",
    "/config/dataset-contracts/{dataset_contract_id}/archive",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: { path: { dataset_contract_id: params.datasetContractId } },
      body: {
        archived: String(formData.get("archived") || "true") === "true"
      }
    }
  );
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=dataset-contract-archive-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=dataset-contract-archived",
    { status: 303 }
  );
}
