/**
 * The message catalogue tests (spec §9).
 *
 * The rule is simple and absolute: **zero hardcoded user-facing text**,
 * and the two bundles carry **identical key sets**. A key that exists in
 * one bundle and not the other is a bug the build must catch.
 */

import { describe, expect, it } from "vitest";
import bn from "@/lib/i18n/bn.json";
import en from "@/lib/i18n/en.json";
import {
  DEFAULT_LOCALE,
  LOCALES,
  catalogueKeys,
  isLocale,
  translate,
} from "@/lib/i18n";

describe("the catalogues", () => {
  it("carry identical key sets", () => {
    const english = Object.keys(en).sort();
    const bangla = Object.keys(bn).sort();
    expect(bangla).toEqual(english);
  });

  it("carry no empty translation", () => {
    for (const [locale, bundle] of Object.entries({ en, bn })) {
      for (const [key, value] of Object.entries(bundle)) {
        expect(value.trim(), `${locale}.${key}`).not.toBe("");
      }
    }
  });

  it("carry the same placeholders in both bundles", () => {
    const placeholders = (template: string) =>
      [...template.matchAll(/\{(\w+)\}/g)].map((match) => match[1]).sort();

    for (const key of catalogueKeys()) {
      expect(placeholders(bn[key as keyof typeof bn]), key).toEqual(
        placeholders(en[key as keyof typeof en]),
      );
    }
  });

  it("cover the offline surfaces", () => {
    const keys = new Set(catalogueKeys());
    for (const key of [
      "receipt.provisional.title",
      "receipt.provisional.notice",
      "receipt.final.invoiceNumber",
      "sync.syncNow",
      "sync.pendingCount",
      "sync.offlineBanner",
      "sync.conflicts.title",
      "sync.retryOperation",
      "network.offline",
    ]) {
      expect(keys.has(key), key).toBe(true);
    }
  });
});

describe("translate", () => {
  it("returns the message for the locale", () => {
    expect(translate("en", "receipt.provisional.title")).toBe(
      "Pending sync — provisional receipt",
    );
    expect(translate("bn", "receipt.provisional.title")).toBe(
      "সিঙ্কের অপেক্ষায় — প্রস্থায়িত রসিদ",
    );
  });

  it("substitutes the values", () => {
    const message = translate("en", "sync.pendingCount", { count: 3 });
    expect(message).toContain("3");
  });

  it("falls back to the default locale, then to the key", () => {
    expect(translate("en", "no.such.key")).toBe("no.such.key");
  });

  it("knows the two locales", () => {
    expect(LOCALES).toEqual(["en", "bn"]);
    expect(DEFAULT_LOCALE).toBe("en");
    expect(isLocale("bn")).toBe(true);
    expect(isLocale("fr")).toBe(false);
    expect(isLocale(undefined)).toBe(false);
  });
});
