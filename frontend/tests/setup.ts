import "fake-indexeddb/auto";

/**
 * The test environment.
 *
 * `jsdom` does not implement the Web Crypto `subtle` API, which the
 * offline stack relies on for the payload hash. Node's own webcrypto
 * fills the gap, so the hash the client computes is the same one the
 * server computes.
 */
import { webcrypto } from "node:crypto";

if (!globalThis.crypto?.subtle) {
  Object.defineProperty(globalThis, "crypto", {
    value: webcrypto,
    configurable: true,
    writable: true,
  });
}
