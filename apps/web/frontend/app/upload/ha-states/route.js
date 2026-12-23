
import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

export async function POST(request) {
  const formData = await request.formData();
  const file = formData.get("file");

  if (!file) {
    return redirectTo(
      "/upload?error=ha-upload-failed",
      { status: 303 }
    );
  }

  let states;
  try {
    const text = await file.text();
    states = JSON.parse(text);
  } catch {
    return redirectTo(
      "/upload?error=ha-upload-failed",
      { status: 303 }
    );
  }

  // Accept either a raw HA /api/states array or a pre-wrapped { states } object.
  const body = Array.isArray(states) ? { states } : states;

  const response = await backendRequest("/api/ha/ingest", {
    method: "POST",
    cookieHeader: request.headers.get("cookie") || "",
    body: JSON.stringify(body),
    contentType: "application/json",
  });

  if (!response.ok) {
    return redirectTo(
      "/upload?error=ha-upload-failed",
      { status: 303 }
    );
  }

  return redirectTo(
    "/homelab?notice=ha-ingested",
    { status: 303 }
  );
}
