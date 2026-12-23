// @ts-check

import { NextResponse } from "next/server";

/**
 * Redirect with the Location left as given, so an app path stays relative and
 * the browser resolves it against the address it used.
 *
 * Route handlers must not build redirects from `request.url`: the standalone
 * server derives that from its bind address (https://0.0.0.0:8081 in the
 * container), not from the address the browser asked for.
 *
 * @param {string | URL} location an app path, or an absolute URL elsewhere
 * @param {{ status?: number }} [init]
 */
export function redirectTo(location, init = {}) {
  return new NextResponse(null, {
    status: init.status ?? 307,
    // Headers only carry visible ASCII. Encode the rest; existing %xx stays.
    headers: { location: String(location).replace(/[^\x21-\x7e]+/g, encodeURIComponent) }
  });
}
