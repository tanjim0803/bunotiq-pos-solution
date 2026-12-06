/**
 * The message catalogue check.
 *
 * The two bundles must carry **identical key sets** and the **same
 * placeholders**. A key that exists in one bundle and not the other is
 * a bug that would show a raw key to the staff member, so the build
 * stops here.
 *
 * Run it with `npm run check:messages`.
 */

import { readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const i18nDirectory = join(here, "..", "src", "lib", "i18n");

/** The placeholders a template uses — `{name}`. */
function placeholders(template) {
  return [...String(template).matchAll(/\{(\w+)\}/g)]
    .map((match) => match[1])
    .sort()
    .join(",");
}

/** Read every `*.json` bundle in the i18n directory. */
function readBundles() {
  const bundles = new Map();

  for (const file of readdirSync(i18nDirectory)) {
    if (!file.endsWith(".json")) continue;
    const locale = file.replace(/\.json$/, "");
    bundles.set(
      locale,
      JSON.parse(readFileSync(join(i18nDirectory, file), "utf8")),
    );
  }

  return bundles;
}

const bundles = readBundles();

if (bundles.size === 0) {
  console.error("No message bundles were found.");
  process.exit(1);
}

const [defaultLocale, ...otherLocales] = [...bundles.keys()];
const reference = bundles.get(defaultLocale);
const failures = [];

for (const locale of otherLocales) {
  const bundle = bundles.get(locale);

  // Missing keys.
  for (const key of Object.keys(reference)) {
    if (!(key in bundle)) {
      failures.push(`${locale}: missing the key "${key}".`);
      continue;
    }

    // Empty translations.
    if (String(bundle[key]).trim() === "") {
      failures.push(`${locale}: the key "${key}" is empty.`);
      continue;
    }

    // Placeholders that do not match.
    const expected = placeholders(reference[key]);
    const actual = placeholders(bundle[key]);
    if (expected !== actual) {
      failures.push(
        `${locale}: the key "${key}" uses the placeholders ` +
          `(${actual}) but ${defaultLocale} uses (${expected}).`,
      );
    }
  }

  // Extra keys.
  for (const key of Object.keys(bundle)) {
    if (!(key in reference)) {
      failures.push(`${locale}: the key "${key}" is not in ${defaultLocale}.`);
    }
  }
}

if (failures.length > 0) {
  console.error("The message catalogues do not match:");
  for (const failure of failures) console.error(`  ${failure}`);
  process.exit(1);
}

const total = Object.keys(reference).length;
console.log(
  `The message catalogues match: ${bundles.size} locales, ${total} keys each.`,
);
