---
title: Cross-cutting concerns in system design
tags: [framework, adoption, architecture, utilities]
last_updated: 2027-01-02
---

# Cross-cutting concerns in system design

Use this note during volatility-based decomposition (VBD). It applies the [adopted Util standard](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/implementation-standards/architecture/util-components.md) and [volatility analysis](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/the-method/system-design/volatility-analysis.md) to a component review.

## Identify what changes

Juval Löwy places common infrastructure in a Utilities bar alongside the application layers. A Resource Access component exposes business operations on a resource. See [Righting Software, slide 57](https://sddvault.s3.amazonaws.com/presentation-slides/sdd2022/Righting%20Software.pdf#page=29) and [Löwy on infrastructure volatility, 32:22](https://se-radio.net/2020/04/episode-407-juval-lowy-on-righting-software/).

Ask what would have to change if the technical provider changed tomorrow. Then ask what would have to change if business policy changed while the provider stayed the same. Give each change an owner.

| Review question | Design consequence |
| --- | --- |
| Could an unrelated application use the same capability with the same meaning? | Consider existing infrastructure, Ifx or a Util. Multiple callers alone do not establish a cross-cutting concern. |
| Does the capability decide eligibility, authority, deadlines or the next business action? | Keep the decision with the application owner. A Manager coordinates the workflow. An Engine can evaluate a supplied rule. |
| Would losing the record change business rights, obligations or recovery? | Keep the authoritative record behind its owning Access contract. A diagnostic log cannot serve as the only record. |
| Must the behavior continue after a host fails? | Define the failure boundary and test it. A separate process or host alone does not justify another business component. |

Keep routine logging, tracing, metrics, hardware queries and message transport out of the business component inventory. Describe their providers and deployment in implementation guidance. Keep observable business outcomes and failure requirements in the system design. A utility can hide a subsystem behind one technical interface. Keep application terms, policy and authoritative business records outside that interface.

## Example of independent escalation

A fulfillment service must contact a duty officer if a shipment remains unconfirmed. A technical supervisor can detect an unavailable process. A delivery utility can send a message and return a provider receipt. Neither fact determines whether a shipment is overdue.

The workflow owner determines which shipment needs intervention, who may acknowledge it and when to escalate. Its independently hosted role needs access to the approved policy and its own durable record when the primary host fails. The record distinguishes delivery, acknowledgment and resolution. A delivery receipt does not close the obligation.

## Review before approval

1. Replace the delivery provider. Check that business rules and records retain their meaning.
2. Change the escalation deadline or authorized responder. Check that the transport interface stays unchanged.
3. Stop the primary host and disable the diagnostic exporter. Verify that the required business action still occurs.
4. Restart after delivery but before acknowledgment. Verify that the original deadline and unresolved obligation survive.
5. Record the business owner, technical dependency, authoritative record and failure test in the suite decision record.

Return to the [adoption guide](adoption.md#resolve-the-two-ifx-layers) for the distinction between upstream Ifx and suite-local capabilities.

[Topic index](index.md) · [Table of contents](toc.md)
