# QuantRelease Privacy Policy

Effective date: December 21, 2026

QuantRelease is an Atlassian Forge application that analyzes release-risk evidence in the Atlassian cloud site on which it is installed.

## Data accessed

Depending on the permissions approved during installation, QuantRelease may read Jira work-item data, Confluence content metadata or content, Teamwork Graph relationship data, and basic user or team context needed to render the release-risk analysis.

## Data use

The data is used only to calculate and explain release-risk evidence inside the Atlassian experience. QuantRelease does not sell personal data, use customer content for advertising, or train external models on customer content.

## Data storage and retention

QuantRelease is designed as a bounded, read-oriented analysis app. It does not require a separate customer database and does not intentionally retain Jira or Confluence customer content outside the Atlassian-hosted execution environment. Transient processing data may exist only for the duration needed to render a response or diagnose application errors through Atlassian platform logs.

## Credentials and secrets

No user passwords or personal API tokens are requested by the application. Any optional external inference configuration is controlled by the app operator and is not entered by end users.

## Sharing

Data is not sold or shared with third parties for their independent marketing use. If optional inference providers are configured by the app operator, prompts should be limited and operationally necessary; deterministic local analysis remains available without external inference.

## Security

QuantRelease uses Atlassian Forge authentication, permission scopes, and product context. Access is limited to the scopes shown during installation.

## Contact

For privacy questions or deletion requests, contact the developer through the project issue tracker: https://github.com/eewnah1/Agentic-Quant-Operations/issues

This policy may be updated as the project evolves. Material updates will be reflected in this repository.
