/**
 * The API client.
 *
 * Two things are pinned here, and both were wrong at some point:
 *
 * - the **CSRF cookie name**. The client read `csrf_token` while the
 *   server sets `bunotiq_csrf`. Every authenticated write was refused
 *   with `403 auth.csrf_failed`, and the symptom reads like a
 *   permissions problem rather than a typo.
 * - the **new verbs**. `put`, `patch` and `del` are what the Phase 6
 *   pages need; without them every update had to be a hand-rolled
 *   `request`.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  CSRF_COOKIE_NAME,
  del,
  get,
  patch,
  post,
  put,
  readCookie,
  request,
  upload,
} from "@/lib/offline/api";

/** The last fetch call, for the assertions. */
function lastCall(): [string, RequestInit] {
  const mock = globalThis.fetch as unknown as ReturnType<typeof vi.fn>;
  const calls = mock.mock.calls;
  return calls[calls.length - 1] as [string, RequestInit];
}

/** The headers of the last fetch call. */
function lastHeaders(): Headers {
  const [, init] = lastCall();
  return new Headers(init.headers);
}

describe("the API client", () => {
  beforeEach(() => {
    globalThis.fetch = vi.fn(async () =>
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    ) as unknown as typeof fetch;
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  describe("the CSRF cookie", () => {
    it("is named the way the server names it", () => {
      // The backend's `CSRF_COOKIE_NAME`. Reading the wrong name is not
      // a subtle failure — every write is refused.
      expect(CSRF_COOKIE_NAME).toBe("bunotiq_csrf");
    });

    it("is read from the document", () => {
      document.cookie = "bunotiq_csrf=token-abc";

      expect(readCookie("bunotiq_csrf")).toBe("token-abc");
      expect(readCookie("not_there")).toBeNull();
    });

    it("is sent as the CSRF header", async () => {
      document.cookie = "bunotiq_csrf=token-abc";

      await post("/customers", { name: "Someone" });

      expect(lastHeaders().get("X-CSRF-Token")).toBe("token-abc");
    });

    it("is not sent when the cookie is absent", async () => {
      // jsdom keeps the document's cookies between the tests, so the
      // one set above has to be cleared explicitly.
      document.cookie =
        "bunotiq_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";

      await post("/customers", { name: "Someone" });

      expect(lastHeaders().get("X-CSRF-Token")).toBeNull();
    });
  });

  describe("the verbs", () => {
    it("get sends a GET", async () => {
      await get("/customers");

      const [url, init] = lastCall();
      expect(url).toContain("/api/v1/customers");
      expect(init.method).toBe("GET");
    });

    it("post sends a POST with a JSON body", async () => {
      await post("/customers", { name: "Someone" });

      const [url, init] = lastCall();
      expect(url).toContain("/api/v1/customers");
      expect(init.method).toBe("POST");
      expect(init.body).toBe(JSON.stringify({ name: "Someone" }));
      expect(lastHeaders().get("Content-Type")).toBe("application/json");
    });

    it("put sends a PUT", async () => {
      await put("/customers/1", { name: "Someone" });

      const [, init] = lastCall();
      expect(init.method).toBe("PUT");
    });

    it("patch sends a PATCH", async () => {
      await patch("/customers/1", { name: "Someone" });

      const [, init] = lastCall();
      expect(init.method).toBe("PATCH");
    });

    it("del sends a DELETE", async () => {
      await del("/attachments/1");

      const [url, init] = lastCall();
      expect(url).toContain("/api/v1/attachments/1");
      expect(init.method).toBe("DELETE");
    });

    it("appends the query parameters", async () => {
      await get("/customers", { page: 2, page_size: 50, search: "ann" });

      const [url] = lastCall();
      expect(url).toContain("page=2");
      expect(url).toContain("page_size=50");
      expect(url).toContain("search=ann");
    });

    it("omits an undefined query parameter", async () => {
      await get("/customers", { page: 1, search: undefined });

      const [url] = lastCall();
      expect(url).toContain("page=1");
      expect(url).not.toContain("search=");
    });
  });

  describe("the multipart upload", () => {
    it("does not set the Content-Type by hand", async () => {
      // The browser must add it, with the multipart boundary. Setting it
      // by hand produces a body the server cannot parse.
      const form = new FormData();
      form.append("file", new Blob(["bytes"]), "scan.png");

      await upload("/prescriptions/1/attachments", form);

      expect(lastHeaders().get("Content-Type")).toBeNull();
    });

    it("sends a POST", async () => {
      const form = new FormData();
      form.append("file", new Blob(["bytes"]), "scan.png");

      await upload("/prescriptions/1/attachments", form);

      const [, init] = lastCall();
      expect(init.method).toBe("POST");
      expect(init.body).toBe(form);
    });
  });

  describe("the errors", () => {
    it("carry the server's code and message", async () => {
      globalThis.fetch = vi.fn(async () =>
        new Response(
          JSON.stringify({
            error: {
              code: "customer.group_default_exists",
              message: "A default group already exists.",
              params: { field: "is_default" },
            },
          }),
          { status: 409, headers: { "Content-Type": "application/json" } },
        ),
      ) as unknown as typeof fetch;

      const failure = await request("/customer-groups", {
        method: "POST",
      }).catch((caught: unknown) => caught as ApiError);

      expect(failure).toBeInstanceOf(ApiError);

      const error = failure as ApiError;
      expect(error.status).toBe(409);
      expect(error.code).toBe("customer.group_default_exists");
      expect(error.message).toBe("A default group already exists.");
      expect(error.params).toEqual({ field: "is_default" });
    });

    it("treat a network failure as offline", async () => {
      globalThis.fetch = vi.fn(async () => {
        throw new TypeError("Failed to fetch");
      }) as unknown as typeof fetch;

      const failure = await request("/customers").catch(
        (caught: unknown) => caught as ApiError,
      );

      expect(failure).toBeInstanceOf(ApiError);

      const error = failure as ApiError;
      expect(error.isOffline).toBe(true);
      expect(error.status).toBe(0);
    });

    it("recognise a revoked device", async () => {
      const error = new ApiError(403, "device.revoked", "Revoked.");

      expect(error.isRevoked).toBe(true);
      expect(error.isOffline).toBe(false);
    });

    it("return nothing for a 204", async () => {
      globalThis.fetch = vi.fn(async () => new Response(null, { status: 204 }));

      await expect(request("/attachments/1", { method: "DELETE" })).resolves.toBeUndefined();
    });
  });
});
