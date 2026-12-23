// @ts-check


import { backendRequest } from "@/lib/backend";
import { parseColumnsSpec } from "@/lib/config-spec";
import { redirectTo } from "@/lib/redirect";

/** @param {Request} request */
export async function POST(request) {
  const formData = await request.formData();
  /** @type {import("@/lib/backend").RequestBodyForMethodPath<"post", "/config/dataset-contracts">["columns"]} */
  let columns = [];
  try {
    columns = /** @type {import("@/lib/backend").RequestBodyForMethodPath<"post", "/config/dataset-contracts">["columns"]} */ (
      parseColumnsSpec(formData.get("columns_spec"))
    );
  } catch {
    return redirectTo(
      "/control/catalog?error=dataset-contract-failed",
      { status: 303 }
    );
  }
  const response = await backendRequest("post", "/config/dataset-contracts", {
    cookieHeader: request.headers.get("cookie") || "",
    body: {
      dataset_contract_id: String(formData.get("dataset_contract_id") || ""),
      dataset_name: String(formData.get("dataset_name") || ""),
      version: Number.parseInt(String(formData.get("version") || "1"), 10) || 1,
      allow_extra_columns: String(formData.get("allow_extra_columns") || "false") === "true",
      columns
    }
  });
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=dataset-contract-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=dataset-contract-created",
    { status: 303 }
  );
}
