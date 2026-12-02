import type { Metadata } from "next";
import { LegalDoc } from "@/components/legal/legal-doc";

export const metadata: Metadata = {
  title: "Terms of Service",
  description: "The terms that apply to the BunotiQ pharmacy workspace.",
};

export default function TermsPage() {
  return (
    <LegalDoc title="Terms of Service" updated="2 December 2026">
      <section>
        <h2>Demo workspace</h2>
        <p>
          BunotiQ is currently a design demo. It does not create live accounts,
          process payments, or store real patient or prescription records. Any
          information you enter is sample data and is not sent to a server.
        </p>
      </section>

      <section>
        <h2>Using the workspace</h2>
        <p>
          You may use the demo to explore inventory, sales, prescriptions and
          reporting screens. Do not enter real customer, patient or payment
          information into this build.
        </p>
      </section>

      <section>
        <h2>No warranty</h2>
        <p>
          The demo is provided as-is for evaluation. Features, prices and screen
          content may change without notice, and no availability or fitness
          guarantee is made.
        </p>
      </section>

      <section>
        <h2>Questions</h2>
        <p>
          If something in these terms is unclear, email{" "}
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