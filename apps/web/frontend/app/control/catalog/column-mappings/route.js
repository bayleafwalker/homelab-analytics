// @ts-check


import { backendRequest } from "@/lib/backend";
import { parseRulesSpec } from "@/lib/config-spec";
import { redirectTo } from "@/lib/redirect";

/** @param {Request} request */
export async function POST(request) {
  const formData = await request.formData();
  /** @type {import("@/lib/backend").RequestBodyForMethodPath<"post", "/config/column-mappings">["rules"]} */
  let rules = [];
  try {
    rules = /** @type {import("@/lib/backend").RequestBodyForMethodPath<"post", "/config/column-mappings">["rules"]} */ (
      parseRulesSpec(formData.get("rules_spec"))
    );
  } catch {
    return redirectTo(
      "/control/catalog?error=column-mapping-failed",
      { status: 303 }
    );
  }
  const response = await backendRequest("post", "/config/column-mappings", {
    cookieHeader: request.headers.get("cookie") || "",
    body: {
      column_mapping_id: String(formData.get("column_mapping_id") || ""),
      source_system_id: String(formData.get("source_system_id") || ""),
      dataset_contract_id: String(formData.get("dataset_contract_id") || ""),
      version: Number.parseInt(String(formData.get("version") || "1"), 10) || 1,
      rules
    }
  });
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=column-mapping-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=column-mapping-created",
    { status: 303 }
  );
}
