/**
 * What the person may do. Without sign-in (HOMELAB_ANALYTICS_IDENTITY_MODE=disabled)
 * there is no user, and the API lets everybody do all but the admin's part.
 *
 * @param {{ role?: string } | null | undefined} user
 * @returns {string}
 */
export function roleOf(user) {
  return user?.role ?? "operator";
}
