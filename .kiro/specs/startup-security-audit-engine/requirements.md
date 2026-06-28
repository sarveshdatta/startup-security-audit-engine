# Requirements Document — Version 1.0 (MVP)

## Introduction

The Startup Security Audit Engine is an AI-powered, defensive-only application
that helps a startup engineer understand the security risks in their AWS
infrastructure configuration without commissioning a full penetration test. A
signed-in user uploads AWS configuration artifacts; the application parses them,
runs a deterministic security analysis to produce findings, maps findings to
recognized compliance frameworks, computes a security score, uses Amazon
Bedrock to generate plain-language explanations and remediation guidance, and
produces an interactive dashboard and a professional PDF report.

This product is strictly defensive. It analyzes and explains risk and
remediation. It never produces exploit code, attack payloads, or offensive
tooling. This is a hard safety requirement (Requirement 11) governing all
analysis and generation behavior.

### Version 1.0 scope

V1.0 is a deliberately small, single-user MVP. The following are explicitly
**out of scope / deferred**: multi-tenancy and tenant isolation, role-based
access control, MFA, a multi-cloud plugin architecture, Azure/GCP, Redis,
OpenSearch, EventBridge, SQS, Lambda, ECS, Kubernetes/Docker scanning, CI/CD
scanning, asynchronous background workers, scheduled scans, email
notifications, team collaboration, billing, advanced attack-chain reasoning,
and compliance frameworks beyond AWS Well-Architected Security Pillar, CIS AWS
Foundations, and OWASP Top 10.

Analysis runs **synchronously** in-process: an upload is parsed, analyzed,
scored, explained, and assembled into a report as part of handling the request
(no queues or workers).

## Glossary

- **Audit_Engine**: The overall V1.0 application (backend API + frontend).
- **User**: An authenticated person using the application. In V1.0 each audit is
  owned by exactly one user; there is no tenant/organization grouping.
- **Auth_Service**: Authentication component backed by Amazon Cognito (JWT).
- **Upload_Service**: Accepts and validates uploaded AWS configuration inputs
  and stores artifacts.
- **Parser**: Converts uploaded artifacts into a normalized internal model.
- **Analyzer**: The deterministic, rule-based security engine that produces
  Findings from the normalized model.
- **AI_Explainer**: Uses Amazon Bedrock to generate plain-language explanations
  and remediation guidance grounded in deterministic Findings.
- **Compliance_Mapper**: Maps Findings to controls in enabled frameworks.
- **Scoring_Service**: Computes the Security_Score from Findings.
- **Report_Service**: Assembles dashboard data and generates the PDF report.
- **Audit**: A persisted record of one analysis run (inputs metadata, findings,
  score, compliance, report), owned by a User.
- **Finding**: A single identified security issue (severity, category, affected
  resource, evidence, remediation reference).
- **Security_Score**: A normalized numeric score (0-100) derived from Findings.
- **Severity**: Critical, High, Medium, Low, or Informational.
- **Defensive_Only_Constraint**: The hard rule that the platform must never
  produce exploit code, attack payloads, weaponized scripts, or offensive
  tooling.

## Requirements

### Requirement 1: Authentication

**User Story:** As a startup engineer, I want to securely sign in, so that only I
can access my uploaded configurations and reports.

#### Acceptance Criteria

1. WHEN a User submits valid credentials, THE Auth_Service SHALL establish an
   authenticated session backed by a Cognito-issued token.
2. IF a request presents an invalid, expired, or malformed token, THEN THE
   Auth_Service SHALL reject it with an authentication error.
3. WHILE a request is unauthenticated, THE Audit_Engine SHALL deny access to
   audit data and reports.
4. WHEN a User requests sign-out, THE Auth_Service SHALL terminate the active
   session.

### Requirement 2: User Ownership of Audits

**User Story:** As a User, I want my audits to be private to me, so that no other
user can read or modify them.

#### Acceptance Criteria

1. WHEN an Audit is created, THE Audit_Engine SHALL associate it with the
   authenticated User as its owner.
2. WHEN a User requests an Audit, THE Audit_Engine SHALL return it only IF the
   Audit is owned by that User.
3. THE Audit_Engine SHALL exclude Audits owned by other Users from all query
   results returned to a User.

### Requirement 3: File Upload and Validation

**User Story:** As a User, I want to upload one or more AWS configuration
artifacts, so that the application can analyze my environment.

#### Acceptance Criteria

1. THE Upload_Service SHALL accept input of each of the following types:
   Terraform configuration, CloudFormation template, IAM configuration, VPC
   configuration, Security Group configuration, and GitHub repository URL.
2. WHEN a User uploads at least one valid input, THE Upload_Service SHALL create
   an Audit owned by the User.
3. IF an uploaded input fails validation against its declared type, THEN THE
   Upload_Service SHALL reject that input and return a descriptive validation
   error identifying the input and the reason.
4. IF an uploaded input exceeds the configured maximum size, THEN THE
   Upload_Service SHALL reject the input and return a size-limit error stating
   the maximum allowed size.
5. WHERE an input is a GitHub repository URL, THE Upload_Service SHALL validate
   the URL format before accepting the input.
6. THE Upload_Service SHALL persist accepted artifacts to durable object
   storage.

### Requirement 4: AWS Configuration Parsing and Normalization

**User Story:** As a User, I want my configurations parsed reliably, so that
analysis is accurate regardless of source format.

#### Acceptance Criteria

1. WHEN a valid input is accepted, THE Parser SHALL parse it into a normalized
   internal representation of resources, identities, and network rules.
2. IF an accepted input cannot be parsed, THEN THE Parser SHALL record a parse
   error against that input and mark it unprocessable without aborting the
   remaining inputs.
3. FOR ALL successfully parsed inputs, deserializing a stored normalized
   representation and then re-serializing it SHALL produce an equivalent
   normalized representation.

### Requirement 5: AWS Security Analysis and Finding Generation

**User Story:** As a User, I want the application to detect misconfigurations and
risks, so that I understand my exposure.

#### Acceptance Criteria

1. WHEN an Audit's inputs are normalized, THE Analyzer SHALL evaluate the
   normalized representation against the configured security rule set.
2. WHEN the Analyzer detects a security issue, THE Analyzer SHALL create a
   Finding containing a Severity, a category, the affected resource identifier,
   supporting evidence, and a remediation reference.
3. THE Analyzer SHALL assign each Finding exactly one Severity from the set
   {Critical, High, Medium, Low, Informational}.
4. WHERE IAM configuration is present, THE Analyzer SHALL evaluate it for
   over-permissive access and produce IAM Findings.
5. WHERE VPC or Security Group configuration is present, THE Analyzer SHALL
   evaluate network exposure and produce Network Findings.
6. WHEN a Finding identifies a publicly exposed resource, THE Analyzer SHALL
   classify its Severity as High or Critical.
7. WHEN the Analyzer detects an exposed secret within submitted inputs, THE
   Analyzer SHALL create a Secrets Exposure Finding with Severity High or
   Critical, and THE Audit_Engine SHALL redact the secret value in the stored
   and displayed Finding.
8. WHEN analysis completes for an Audit, THE Analyzer SHALL set the Audit state
   to completed; IF analysis fails, THEN it SHALL set the state to failed and
   record the failure reason.

### Requirement 6: Compliance Mapping

**User Story:** As a User, I want findings mapped to recognized frameworks, so I
can evaluate posture against industry standards.

#### Acceptance Criteria

1. WHEN a Finding is created, THE Compliance_Mapper SHALL map it to applicable
   controls within each enabled framework where a corresponding control exists.
2. THE Compliance_Mapper SHALL support exactly these frameworks: AWS
   Well-Architected Security Pillar, CIS AWS Foundations, and OWASP Top 10.
3. IF no corresponding control exists in a given framework for a Finding, THEN
   THE Compliance_Mapper SHALL record that the Finding is unmapped for that
   framework.
4. THE Compliance_Mapper SHALL produce a per-Audit compliance summary of covered
   and unmapped controls per framework.

### Requirement 7: Security Scoring

**User Story:** As a User, I want a single security score, so I can quickly gauge
overall posture.

#### Acceptance Criteria

1. WHEN analysis completes for an Audit, THE Scoring_Service SHALL compute a
   Security_Score in the inclusive range 0 to 100.
2. THE Scoring_Service SHALL compute the Security_Score deterministically from
   the Audit's Findings and their Severities.
3. WHEN two Audits have identical sets of Findings and Severities, THE
   Scoring_Service SHALL assign both the same Security_Score.
4. WHEN a Finding of higher Severity is added to an Audit's Finding set, THE
   Scoring_Service SHALL compute a Security_Score no higher than the score
   computed without that Finding.

### Requirement 8: AI Explanation and Remediation

**User Story:** As a User, I want plain-language explanations and remediation
guidance, so I can understand and fix the most important issues first.

#### Acceptance Criteria

1. WHEN analysis completes for an Audit, THE AI_Explainer SHALL generate, for
   every Finding, a plain-language explanation and a remediation recommendation
   grounded in that Finding.
2. WHERE a remediation can be achieved with an AWS-native service, THE
   AI_Explainer SHALL recommend the AWS-native service.
3. WHEN the AI_Explainer generates a remediation recommendation, THE
   AI_Explainer SHALL include a relative cost indicator from {Low, Medium,
   High}.
4. THE Audit_Engine SHALL present remediation items ordered by Severity from
   Critical to Informational.
5. IF the AI_Explainer is unavailable for a Finding, THEN THE Audit_Engine SHALL
   retain the deterministic Finding and mark the AI explanation as unavailable
   without failing the Audit.

### Requirement 9: Dashboard

**User Story:** As a User, I want an interactive dashboard, so I can see my
posture at a glance.

#### Acceptance Criteria

1. WHEN a User opens the dashboard for a completed Audit, THE Report_Service
   SHALL present the overall Security_Score.
2. WHEN a User opens the dashboard, THE Report_Service SHALL present the risk
   distribution as Finding counts grouped by Severity.
3. WHEN a User opens the dashboard, THE Report_Service SHALL present the list of
   Critical Severity Findings.
4. WHEN a User opens the dashboard, THE Report_Service SHALL present the
   compliance status per enabled framework.
5. WHEN a User opens the dashboard, THE Report_Service SHALL present the
   remediation progress as the proportion of Findings marked resolved.
6. WHEN a User marks a Finding resolved, THE Audit_Engine SHALL update the
   remediation progress.

### Requirement 10: PDF Report

**User Story:** As a User, I want a professional downloadable report, so I can
share appropriate detail with stakeholders.

#### Acceptance Criteria

1. WHEN an Audit reaches the completed state, THE Report_Service SHALL assemble
   a report containing an executive summary, the Security_Score, the risk
   distribution, the compliance summary, and all Findings with evidence and
   remediation.
2. WHEN a User requests an executive PDF export, THE Report_Service SHALL
   generate a PDF containing the executive summary, Security_Score, risk
   distribution, and compliance status without low-level technical evidence.
3. WHEN a User requests a technical PDF export, THE Report_Service SHALL generate
   a PDF containing all Findings with supporting evidence, compliance mappings,
   and remediation recommendations.
4. THE Report_Service SHALL include the Defensive_Only_Constraint disclosure in
   every generated report.

### Requirement 11: Defensive-Only Safety Constraint

**User Story:** As a User, I want strict guarantees that the platform is
defensive only, so it cannot be misused to attack systems.

#### Acceptance Criteria

1. THE Audit_Engine SHALL restrict all generated output to analysis, conceptual
   explanation, compliance mapping, and remediation guidance.
2. WHEN the AI_Explainer generates any output, THE AI_Explainer SHALL exclude
   executable exploit code, attack payloads, weaponized scripts, and offensive
   tooling from that output.
3. IF a User request asks the Audit_Engine to produce exploit code, attack
   payloads, or offensive tooling, THEN THE Audit_Engine SHALL refuse and return
   a defensive-scope message.
4. THE Audit_Engine SHALL validate generated AI output against the
   Defensive_Only_Constraint before persisting or displaying it; IF validation
   fails, THEN it SHALL withhold the output and record a constraint violation.

### Requirement 12: Audit History and Lifecycle

**User Story:** As a User, I want to view and manage my past audits, so I can
track progress and retain records.

#### Acceptance Criteria

1. WHEN a User requests their audit history, THE Audit_Engine SHALL return the
   User's Audits ordered by creation time descending.
2. WHILE an Audit is processing, THE Audit_Engine SHALL report its current
   status to the requesting User.
3. WHEN a User requests deletion of an Audit they own, THE Audit_Engine SHALL
   remove the Audit and its associated stored artifacts and reports, rendering
   them unretrievable through the application.

### Requirement 13: Data Protection

**User Story:** As a User, I want my data encrypted and handled securely, so that
sensitive infrastructure details are not exposed.

#### Acceptance Criteria

1. THE Audit_Engine SHALL encrypt Audits and uploaded inputs at rest.
2. THE Audit_Engine SHALL transmit all data between clients and services over
   encrypted connections.
3. THE Audit_Engine SHALL exclude secret values and raw credentials from logs.

### Requirement 14: Synchronous Processing and Status

**User Story:** As a User, I want my upload analyzed promptly and to know when
it is ready, so I can review results without managing background jobs.

#### Acceptance Criteria

1. WHEN a User uploads valid inputs, THE Audit_Engine SHALL run parsing,
   analysis, scoring, compliance mapping, AI explanation, and report assembly
   for that Audit, then set the Audit state to completed or failed.
2. WHEN an Audit reaches a terminal state, THE Audit_Engine SHALL make the
   results retrievable via the dashboard and report endpoints.
3. IF processing fails, THEN THE Audit_Engine SHALL set the Audit state to
   failed and record a failure reason, leaving any successfully produced
   deterministic results intact.

## MVP Scope (Version 1.0)

All requirements above (1–14) are in scope for Version 1.0. Implemented modules:
Authentication, Database (PostgreSQL, user-owned), File Upload (S3), AWS
Configuration Parser, AWS Security Analyzer, Compliance Mapping (AWS
Well-Architected Security Pillar, CIS AWS Foundations, OWASP Top 10), Security
Score, Amazon Bedrock AI Explanation, Dashboard, and PDF Report.

## Out of Scope / Deferred (post-1.0)

Multi-tenancy and tenant isolation; role-based access control; MFA; multi-cloud
plugin architecture; Azure; GCP; Redis; OpenSearch; EventBridge; SQS; Lambda;
ECS; Kubernetes/Docker scanning; CI/CD scanning; asynchronous background
workers; scheduled scans; email notifications; team collaboration; billing;
advanced attack-chain reasoning; compliance frameworks beyond the three named
above.

## Assumptions

- A single user operates on their own audits; there is no organization/tenant
  model in V1.0.
- Users have authority to submit the artifacts they upload and consent to
  analysis; the application analyzes provided configuration, not live systems.
- Amazon Bedrock is reachable at runtime with appropriate credentials; the AI
  layer degrades gracefully when it is not.
- Compliance mappings are informational, not a certification.

## Risks

- AI-generated guidance may be inaccurate; findings/remediation should be
  validated by qualified personnel. Mitigation: evidence references and
  human-review framing.
- The Defensive_Only_Constraint must hold across all AI generations.
  Mitigation: Requirement 11 output validation and refusal behavior.
- Handling sensitive infrastructure data increases breach impact. Mitigation:
  encryption, secret redaction, deletion controls.
- Parsing diverse IaC formats is error-prone. Mitigation: per-input isolation
  and round-trip normalization validation.
