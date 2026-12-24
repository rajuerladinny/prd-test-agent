// Bugs planted in demo/quote.html to prove the reviewed plan catches them.
// `code` must appear exactly once in the page. `breaks` lists the requirements that should fail.
export const requirementCount = 11;
export const bugs = [
  {title: 'The £500 excess discount was dropped', code: 'if (a.excess === 500) pence = pence * 90 / 100;', replacement: '',
    breaks: ['AC-5'], found: 'The page showed £186.00. The requirement says £167.40.'},
  {title: 'Customers with 3 or more claims get a price', code: 'if (a.claims >= 3)', replacement: 'if (a.claims > 3)',
    breaks: ['AC-7'], found: 'The page offered a price. The requirement says no cover is offered.'},
  {title: 'Homes over £1,000,000 are priced online', code: 'if (a.rebuild > 1000000)', replacement: 'if (a.rebuild > 10000000)',
    breaks: ['AC-8'], found: 'The page showed a price. The requirement says to ask the customer to call.'},
  {title: 'Any text is accepted as a postcode', code: "if (!POSTCODE.test(a.postcode)) return 'Enter a valid UK postcode';", replacement: '',
    breaks: ['AC-2'], found: 'The page accepted 12345 as a postcode. No error message appeared.'},
  {title: 'Refreshing the page loses the quote', code: "if (quote) sessionStorage.setItem('quote', JSON.stringify(quote));\n  else ", replacement: '',
    breaks: ['AC-11'], found: 'The price was gone after a refresh.'},
];

export function plant(page, bug) {
  if (page.split(bug.code).length !== 2) throw Error('The planted bug no longer matches the page: ' + bug.title);
  return page.replace(bug.code, () => bug.replacement);
}
