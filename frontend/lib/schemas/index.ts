/**
 * Shared domain contracts mirrored for TypeScript consumption.
 *
 * These types mirror the authoritative Python contracts in `shared/schemas`.
 * They are the single source of truth for the frontend and must be kept in
 * sync with the Python definitions.
 *
 * Naming convention: these interfaces use `camelCase`, which is the platform's
 * JSON wire format (HTTP API and persisted JSON) as defined by the API design
 * (design Section 7). The Python domain models use `snake_case`; conversion
 * between the two happens at the API serialization boundary, not here. Enum
 * string values are identical across both languages and must stay that way.
 *
 * Requirements: 5.2, 5.3, 21.3.
 */

/**
 * Finding severity. Each finding has exactly one severity (Requirement 5.3).
 * String values match the Python `Severity` enum exactly.
 */
export enum Severity {
  Critical = "Critical",
  High = "High",
  Medium = "Medium",
  Low = "Low",
  Informational = "Informational",
}

/**
 * Numeric severity ranking where a higher value means more severe. Mirrors
 * `Severity.rank` in Python and underpins scoring and remediation ordering.
 */
export const SEVERITY_RANK: Readonly<Record<Severity, number>> = {
  [Severity.Critical]: 4,
  [Severity.High]: 3,
  [Severity.Medium]: 2,
  [Severity.Low]: 1,
  [Severity.Informational]: 0,
};

/**
 * Cloud provider identifier (Requirement 21.3). Only `AWS` is in scope for the
 * MVP; `Azure`/`GCP` are reserved for forward compatibility (Requirement 21).
 */
export enum Provider {
  AWS = "aws",
  Azure = "azure",
  GCP = "gcp",
}

/** Compliance frameworks (first three are MVP; rest are Phase 2). */
export enum ComplianceFramework {
  AwsWellArchitectedSecurity = "AWS Well-Architected Security Pillar",
  CisAwsFoundations = "CIS AWS Foundations",
  OwaspTop10 = "OWASP Top 10",
  NistCsf = "NIST CSF",
  MitreAttack = "MITRE ATT&CK",
  Iso27001 = "ISO 27001",
}

/** Relative cost of applying a remediation (Requirement 12.4). */
export enum CostIndicator {
  Low = "Low",
  Medium = "Medium",
  High = "High",
}

/**
 * A single identified security issue (Requirements 5.2, 5.3, 21.3).
 *
 * `evidence` for secrets findings must contain only redacted references, never
 * raw secret values (Requirement 7.2).
 */
export interface Finding {
  id: string;
  auditId: string;
  category: string;
  severity: Severity;
  resourceId: string;
  provider: Provider;
  evidence: Record<string, unknown>;
  remediationRef?: string | null;
  resolved: boolean;
}

/** A resource extracted from an input artifact. */
export interface NormalizedResource {
  resourceId: string;
  resourceType: string;
  provider: Provider;
  config: Record<string, unknown>;
}

/** An identity/permission construct (e.g. an IAM principal or policy). */
export interface NormalizedIdentity {
  identityId: string;
  identityType: string;
  provider: Provider;
  statements: Array<Record<string, unknown>>;
}

/** A network exposure rule (e.g. a security group rule). */
export interface NormalizedNetworkRule {
  ruleId: string;
  provider: Provider;
  direction: "ingress" | "egress";
  protocol: string;
  portRange: string;
  source: string;
  config: Record<string, unknown>;
}

/** Canonical, provider-neutral representation of one analyzed environment. */
export interface NormalizedModel {
  provider: Provider;
  resources: NormalizedResource[];
  identities: NormalizedIdentity[];
  networkRules: NormalizedNetworkRule[];
  metadata: Record<string, unknown>;
}

/** A single mapping of a finding to a control within one framework. */
export interface ComplianceMapping {
  findingId: string;
  framework: ComplianceFramework;
  controlId?: string | null;
  unmapped: boolean;
}

/** Per-audit, per-framework rollup of covered and unmapped controls. */
export interface ComplianceSummary {
  auditId: string;
  framework: ComplianceFramework;
  coveredControlIds: string[];
  unmappedFindingIds: string[];
}

/** Guidance for resolving a single finding (Requirements 12.2-12.5). */
export interface RemediationRecommendation {
  findingId: string;
  recommendation: string;
  costIndicator: CostIndicator;
  awsService?: string | null;
  businessImpact?: string | null;
}

/** Assembled audit report (Requirements 13.1, 13.4, 11.1). */
export interface Report {
  auditId: string;
  executiveSummary: string;
  securityScore: number;
  architectureAnalysis: string;
  attackSurfaceAnalysis: string;
  findings: Finding[];
  compliance: ComplianceSummary[];
  remediations: RemediationRecommendation[];
  defensiveOnlyDisclosure: string;
}
