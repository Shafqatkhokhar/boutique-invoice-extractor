# Decision: flag mismatches, do not auto-correct

When a check fails, the invoice is marked `needs-review` with a reason. No value is changed.

**Why**

- A mismatch shows that something is wrong, not what. If the total does not equal subtotal plus tax, the error could be in the total, the tax, the subtotal, the supplier's invoice or our reading of it.
- A "corrected" number looks trustworthy. Staff could pay an amount that is not on the document and never know.
- The supplier may need to send a corrected invoice, so the printed figures must be kept.

**The trade-off**

A person has to check every flagged invoice, including small or obvious errors that software could probably fix. That costs staff time. We accept it because paying or recording a wrong amount is worse, and harder to find later.

**Limits**

- `ok` means the rules passed, not that every value is right. A misread supplier name or a consistent but wrong set of figures would pass.
- Every tax line must be printed. A genuine tax-free invoice without a tax line is sent to review.
- Amounts may differ by up to 0.01 to allow for rounding.
