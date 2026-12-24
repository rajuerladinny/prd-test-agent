# Home insurance quote

A customer answers questions about their home and sees a yearly price, a referral or a decline. The insurer, rules and prices are invented for this example.

## Acceptance criteria
- A customer who leaves the postcode empty is asked to enter it.
- A postcode that is not in UK format is rejected.
- A 3 bedroom house with no claims and a £250 excess costs £186.00 a year.
- Adding contents cover raises that price to £246.00.
- Choosing a £500 excess lowers that price to £167.40.
- One or two claims in the last 5 years raise that price to £223.20.
- Three or more claims in the last 5 years mean no cover is offered and no price is shown.
- A rebuild cost above £1,000,000 asks the customer to call and shows no price.
- A customer who chooses a flat is not asked about the roof.
- A customer who has not confirmed their details gets no price.
- A customer who refreshes the page keeps their quote.

## Notes
- A rebuild cost of exactly £1,000,000 can still be quoted online.
