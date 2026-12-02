import type { Metadata } from "next";
import { LegalDoc } from "@/components/legal/legal-doc";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: "How the BunotiQ demo handles information you enter.",
};

export default function PrivacyPage() {
  return (
    <LegalDoc title="Privacy Policy" updated="2 December 2026">
      <section>
        <h2>What this demo stores</h2>
        <p>
          The BunotiQ demo runs entirely in the browser. Records shown in the
          interface are bundled sample data. Information you type into a form is
          kept in memory for the current page only and is not transmitted or
          saved to a database.
        </p>
      </section>

      <section>
        <h2>Local preferences</h2>
        <p>
          The only value saved in your browser is your colour theme preference.
          It contains no account, customer or health information and can be
          cleared at any time from your browser settings.
        </p>
      </section>

      <section>
        <h2>Real patient data</h2>
        <p>
          Do not enter real patient, prescription or payment information into
          this demo. A production deployment would need a separate privacy
          review, encryption at rest, access controls and audit logging.
        </p>
      </section>

      <section>
        <h2>Contact</h2>
        <p>
          Questions about this demo can go to{" "}
          <a
            href="mailto:support@bunotiq.com"
            className="font-medium text-brand-strong underline underline-offset-2"
          >
            support@bunotiq.com
          </a>
          .
        </p>
      </section>
    </LegalDoc>
  );
}