// Every text of the Almanac pages, and how they write dates and money.
// English is the default; HOMELAB_ANALYTICS_WEB_LANGUAGE=fi picks Finnish, and ?lang= overrides it.

const LANGUAGES = ["en", "fi"];

export function pickLanguage(searchParams) {
  const asked = searchParams?.lang;
  if (LANGUAGES.includes(asked)) return asked;
  const set = process.env.HOMELAB_ANALYTICS_WEB_LANGUAGE;
  return LANGUAGES.includes(set) ? set : "en";
}

const list = (and) => (items) =>
  items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} ${and} ${items.at(-1)}`;

const utc = (day) => new Date(`${day}T00:00:00Z`);
const weekday = (day) => (utc(day).getUTCDay() + 6) % 7;
const dayOf = (day) => Number(day.slice(8, 10));
const monthOf = (value) => Number(value.slice(5, 7)) - 1;

function moneyFormat(locale) {
  return (value, currency, { whole = false, signed = false } = {}) =>
    new Intl.NumberFormat(locale, {
      style: currency ? "currency" : "decimal",
      currency: currency || undefined,
      minimumFractionDigits: whole ? 0 : 2,
      maximumFractionDigits: whole ? 0 : 2,
      signDisplay: signed ? "exceptZero" : "auto"
    })
      .format(Number(value))
      .replace("-", "−");
}

// "6.5 EUR, 12 EUR", as the preview writes prices, in the reader's way.
function priceList(locale, value) {
  return value
    .split(", ")
    .map((part) => {
      const [, amount, currency] = /^(-?[\d.]+) ([A-Z]{3})$/.exec(part) || [];
      if (!amount) return part;
      const style = { style: "currency", currency, minimumFractionDigits: 2, maximumFractionDigits: 6 };
      return new Intl.NumberFormat(locale, style).format(Number(amount));
    })
    .join(", ");
}

const FI_SOURCES = {
  "Home Assistant states": "Home Assistantin tilat",
  "a subscriptions file": "tilaustiedosto",
  "a contract prices file": "sopimushintatiedosto",
  "utility bills and usage": "käyttölaskut ja kulutustiedot",
  "loan repayments": "lainanlyhennykset",
  "a budget file": "budjettitiedosto",
  "a bank account statement": "pankkitilin tiliote"
};

// "3.7k" has one decimal; under a thousand and from ten thousand there is no room.
const compactDecimals = (value) => (Math.abs(Number(value)) < 999.5 || Math.abs(Number(value)) >= 9950 ? 0 : 1);

const enAnd = list("and");
const fiAnd = list("ja");

const EN_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const EN_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const FI_MONTHS = ["tammikuu", "helmikuu", "maaliskuu", "huhtikuu", "toukokuu", "kesäkuu", "heinäkuu", "elokuu", "syyskuu", "lokakuu", "marraskuu", "joulukuu"];
const FI_DAYS = ["maanantai", "tiistai", "keskiviikko", "torstai", "perjantai", "lauantai", "sunnuntai"];
const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

const en = {
  lang: "en",
  join: enAnd,
  money: moneyFormat("en-GB"),
  compact: (value) =>
    new Intl.NumberFormat("en-GB", { notation: "compact", maximumFractionDigits: compactDecimals(value) })
      .format(Math.abs(Number(value)))
      .replace("K", "k"),
  weekdays: EN_DAYS,
  weekdaysShort: EN_DAYS.map((day) => day.slice(0, 3)),
  month: (value) => EN_MONTHS[monthOf(value)],
  monthShort: (value) => EN_MONTHS[monthOf(value)].slice(0, 3),
  monthYear: (value) => `${EN_MONTHS[monthOf(value)]} ${value.slice(0, 4)}`,
  dayShort: (day) => `${dayOf(day)} ${EN_MONTHS[monthOf(day)].slice(0, 3)}`,
  dayLong: (day) => `${EN_DAYS[weekday(day)]} ${dayOf(day)} ${EN_MONTHS[monthOf(day)]}`,
  holidayName: (holiday) => holiday.en,
  when: (iso, zone) =>
    new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: zone }).format(new Date(iso)),

  calendarTitle: "Calendar",

  // Now
  soFar: (month) => `${EN_MONTHS[monthOf(month)]} so far`,
  moneyIn: "in",
  moneyOut: "out",
  inCurrency: (currency) => `Amounts in ${currency}.`,
  otherCurrency: (currency) => `Show ${currency}`,
  nothingKnownMonth: "Nothing is known.",
  net: (amount, sign, partial) => {
    const start = partial ? "As far as is known, " : "";
    const text = sign === 0 ? "as much came in as went out" : sign < 0 ? `${amount} more went out than came in` : `${amount} more came in than went out`;
    return `${start ? start + text : capital(text)}.`;
  },
  movesOut: "Moves between your own accounts are left out.",
  versusAll: (to, now, previousTo, then, stops) =>
    `By ${to}${stops ? ", the last day every account is known," : ""} ${now} had gone out. By ${previousTo} it was ${then}.`,
  versusSome: (names, to, now, previousTo, then) =>
    `From ${enAnd(names)}, ${now} had gone out by ${to}. By ${previousTo} it was ${then}.`,
  notAllKnown: (month) => `Not every account is known for all of ${EN_MONTHS[monthOf(month)]}`,
  aboutAccounts: "Accounts",
  allWhole: "Every account is known for the whole month.",
  accountWhole: (name) => `${name}: known for the whole month.`,
  accountToToday: (name) => `${name}: known up to today.`,
  accountFrom: (name, from) => `${name}: known from ${from}.`,
  accountTo: (name, to, rows) => `${name}: known up to ${to}${rows ? ", going by its bookings" : ""}.`,
  accountBetween: (name, from, to, rows) => `${name}: known from ${from} up to ${to}${rows ? ", going by its bookings" : ""}.`,
  accountNone: (name, month, to, rows) =>
    `${name}: nothing in ${EN_MONTHS[monthOf(month)]}${to ? `, known up to ${to}${rows ? ", going by its bookings" : ""}` : ""}.`,
  previousMonth: "Earlier",
  nextMonth: "Later",
  week: "Week",
  calendar: (month) => `${EN_MONTHS[monthOf(month)]} ${month.slice(0, 4)}`,
  amountsIn: (currency) => `amounts in ${currency}`,
  partly: (names) => `Partly known: ${enAnd(names)} missing.`,
  none: "Not known.",
  later: "Still to come.",
  noPayments: "No payments.",
  noPaymentsKnown: "No payments in what is known.",
  onlyMoves: "Only a move between your own accounts.",
  today: "Today",
  saysIn: (amount) => `${amount} in`,
  saysOut: (amount) => `${amount} out`,
  key: {
    label: "Key",
    in: "In",
    out: "Out",
    over: "More than fits, amount written",
    small: "A small amount",
    move: "Only a move between your own accounts",
    today: "Today",
    holiday: "Sunday or holiday",
    all: "Known",
    some: "An account is missing",
    none: "Not known",
    later: "Still to come",
    chosen: "Chosen day"
  },
  rows: (count) => `All ${count} rows`,
  ownMove: "move between your own accounts",
  noRowsFrom: (names) => `No rows from ${enAnd(names)}.`,
  notKnownLabel: "Not known:",
  missing: (name, { knownTo, rows, knownFrom }) =>
    knownTo ? `${name}, known up to ${knownTo}${rows ? ", going by its bookings" : ""}.` : knownFrom ? `${name}, known from ${knownFrom}.` : `${name}.`,
  dayNone: "No account is known on this day.",
  dayLater: "This day is still to come.",

  months: "The last 12 months",
  inUnit: (currency) => `in ${currency}`,
  inAbove: "In, above the line",
  outBelow: "Out, below it",
  inRow: "In",
  outRow: "Out",
  accountsRow: "Accounts",
  briefAccounts: "Acc.",
  so: "so far",
  of: "of",
  notKnown: "not known",
  monthsHelp: "Press a month to open its calendar. The last line says how many accounts are known for every day of the month so far.",
  monthsCut: "A bar with a gap is cut: its amount is written below.",
  monthsDots: "A dotted month: nothing is known.",
  partlyShort: "partly",

  questions: (count) => `${count} ${count === 1 ? "question" : "questions"} for you`,
  isItYours: (ends) => `Is the account ending ${ends} yours?`,
  paymentsMatch: (count, payee, total, account) =>
    `${count} ${count === 1 ? "payment" : "payments"} to ${payee} (${total}) ${count === 1 ? "matches" : "match"} money in on ${account}.`,
  twice: "If it is yours, that money counts twice until you say so.",
  yes: (account) => `Yes, it is ${account}`,
  no: "No, it is someone else's",

  emptyTitle: "Nothing is known yet",
  emptyLead: "No bank file has been brought in. Bring in one file from your bank, and this calendar fills in.",
  emptyReader: "No bank file has been brought in. Ask someone who can bring one in.",
  bringFile: "Bring in a file",
  noneCountsTitle: "No bank file counts now",
  noneCountsLead: "None of the bank files brought in is counted. History shows what was done with them.",
  seeHistory: "See History",
  newestOf: (shown, total) => `The newest ${shown} of ${total} lines are listed.`,
  daysChange: "Some days change, but no month total does.",
  changedLine: (label, now, before) => `${label}: now ${now}, before ${before}.`,
  price: (value) => priceList("en-GB", value),
  refusal: () => null,

  // History
  historyTitle: "History",
  historyLead: "Every file and every answer about an account, newest first.",
  ownError: {
    answered: "This was already answered.",
    changed: "This was already changed.",
    gone: "There is no question about this payment any more.",
    failed: "It could not be saved. Try again."
  },
  otherMonths: (n) => (n === 1 ? "1 other month changed too" : `${n} other months changed too`),
  updating: "The calendar is being updated. Reload in a moment.",
  unread: "The calendar couldn't be loaded. Reload to try again.",
  answersUnread: "Your answers about accounts couldn't be loaded, so they are not listed. Reload to try again.",
  questionsUnread: "Questions about your accounts couldn't be loaded. Reload to try again.",
  historyEmpty: "Nothing has happened yet",
  historyEmptyLead: "Each file and answer gets a line here.",
  allRuns: "All runs, also refused files",
  action: { imported: "Brought in", taken_back: "Took back", brought_back: "Brought back" },
  answer: { answered: "Answered", taken_back: "Took back the answer", brought_back: "Brought back the answer" },
  answerIs: (own, account) => (own ? `The account is yours: ${account}.` : "The account is someone else's."),
  aboutEnding: (ends, payee) => `Account ending ${ends}${payee ? ` (${payee})` : ""}`,
  by: (actor) => `By ${actor}`,
  byUnknown: "Who did it was not kept then.",
  account: (names) => `${names.length > 1 ? "Accounts" : "Account"}: ${enAnd(names)}`,
  isTakenBack: "Taken back. It counts nowhere now.",
  details: "Details",
  takeBack: "Take back",
  bringBack: "Bring back",
  takeBackThe: "Take back…",
  bringBackThe: "Bring back…",

  // Take back and bring back
  changeTitle: (takeBack, file) => `${takeBack ? "Take back" : "Bring back"}: ${file}`,
  fileKept: "The file is kept, and you can bring it back.",
  fileUnreadable: "Its stored file can't be read, so this can't be undone unless the file is put back.",
  cantNow: "It can't be brought back now.",
  countsAgain: "Its rows count again, and you can take it back again.",
  tryFirst: "Try these first:",
  putBack: "Put the file back, then try again:",
  storedUnreadable: "The stored file of another import can't be read, so nothing can be brought back yet.",
  takeFirst: (file) => `Take back ${file} first, then bring this one back.`,
  takeThat: (file) => `Take back ${file}`,
  will: "What will change",
  figure: "Figure",
  now: "Now",
  after: "After",
  noChange: "no change",
  nothingChanges: "The totals stay the same.",
  monthIn: (month) => `${EN_MONTHS[monthOf(month)]} ${month.slice(0, 4)} in`,
  monthOut: (month) => `${EN_MONTHS[monthOf(month)]} ${month.slice(0, 4)} out`,
  headline: (label) =>
    label.replace(/^Budget for (\d{4}-\d\d)$/, (_, month) => `Budget for ${EN_MONTHS[monthOf(month)]} ${month.slice(0, 4)}`),
  goAway: (n) => `${n} ${n === 1 ? "row goes" : "rows go"} away.`,
  comeBack: (n) => `${n} ${n === 1 ? "row comes" : "rows come"} back.`,
  replaced: (n, takeBack) => `${n} ${n === 1 ? "row changes" : "rows change"} to ${takeBack ? "another file's value" : "this file's value"}.`,
  unchanged: (n) => `${n} ${n === 1 ? "row stays as it is, because another file has it" : "rows stay as they are, because another file has them"} too.`,
  notAll: (month, names) => `${month}: not every day of ${enAnd(names)} will be known.`,
  leaves: (names) =>
    `${enAnd(names)} will leave the calendar. No day is checked for ${names.length > 1 ? "them" : "it"} then, so a day can look known without ${names.length > 1 ? "them" : "it"}.`,
  joins: (names) => `${enAnd(names)} will be in the calendar again, and days are checked for ${names.length > 1 ? "them" : "it"} again.`,
  left: (names) =>
    `${enAnd(names)} ${names.length > 1 ? "are" : "is"} no longer in the calendar, and days are no longer checked for ${names.length > 1 ? "them" : "it"}.`,
  hatched: (n, leave) => `Hatched: what would ${leave ? "leave" : "return"} on ${n} ${n === 1 ? "day" : "days"}.`,
  hatchedKey: "From this file",
  leaveIt: "Leave as it is",
  decideShared: "Look at the shared bookings",
  takenBackTitle: "Taken back",
  broughtBackTitle: "Brought back",
  waiting: (files, n) =>
    `${files === 1 ? "A file is" : `${files} files are`} waiting for you: ${files === 1 ? "its" : "their"} ${n === 1 ? "1 booking doesn't" : `${n} bookings don't`} count yet.`,
  recounted: (n) => `Since an update, ${n === 1 ? "1 booking counts" : `${n} bookings count`} differently.`,
  seeWhy: "See which and why",
  undecided: (n) => `${n === 1 ? "1 booking is" : `${n} bookings are`} perhaps in two files and may count twice.`,
  decide: "Decide",
  noLonger: (file) => `${file} no longer counts anywhere.`,
  again: (file) => `${file} counts again.`,
  follows: "The figures will follow in a moment.",
  monthIs: (month, moneyIn, out) => `${month} is now ${moneyIn} in and ${out} out.`,
  monthWas: (moneyIn, out) => `Before it was ${moneyIn} in and ${out} out.`,
  monthUnknown: (month) => `${month}: nothing is known now.`,
  keptInHistory: "The file is kept. Bring it back whenever you like.",
  see: (month) => `See ${EN_MONTHS[monthOf(month)]}`,
  seeNow: "See the calendar",
  toHistory: "Back to History"
};

const partitive = (value) => `${FI_MONTHS[monthOf(value)]}ta`;
const inMonth = (value) => `${FI_MONTHS[monthOf(value)]}ssa`;
const fiDay = (day) => `${dayOf(day)}.${monthOf(day) + 1}.`;

const fi = {
  lang: "fi",
  join: fiAnd,
  money: moneyFormat("fi-FI"),
  compact: (value) =>
    new Intl.NumberFormat("fi-FI", { notation: "compact", maximumFractionDigits: compactDecimals(value) })
      .format(Math.abs(Number(value)))
      .replace(/\s|\.$/g, ""),
  weekdays: FI_DAYS.map(capital),
  weekdaysShort: ["Ma", "Ti", "Ke", "To", "Pe", "La", "Su"],
  month: (value) => capital(FI_MONTHS[monthOf(value)]),
  monthShort: (value) => capital(FI_MONTHS[monthOf(value)].slice(0, 3)),
  monthYear: (value) => `${capital(FI_MONTHS[monthOf(value)])} ${value.slice(0, 4)}`,
  dayShort: fiDay,
  dayLong: (day) => `${capital(FI_DAYS[weekday(day)])} ${dayOf(day)}. ${partitive(day)}`,
  holidayName: (holiday) => holiday.fi,
  when: (iso, zone) =>
    new Intl.DateTimeFormat("fi-FI", { day: "numeric", month: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: zone }).format(new Date(iso)),

  calendarTitle: "Kalenteri",
  // The site's shell around these pages. In English it has its own words.
  shell: {
    unpublished: {
      text: (needed) => `Osalta sivua puuttuu vielä tietoja. Tuo ${needed.map((name) => FI_SOURCES[name] || "lisää tietoja").join(", ")}, niin se täyttyy.`,
      link: "Siirry tuontiin"
    },
    skip: "Siirry sisältöön",
    home: "Kotonan etusivu",
    primary: "Päävalikko",
    signOut: "Kirjaudu ulos",
    menu: { open: "Valikko", close: "Sulje valikko" },
    palette: {
      jump: "Siirry sivulle",
      search: "Etsi sivuja",
      pages: "Sivut",
      here: "Olet tässä",
      noMatch: "Mikään sivu ei vastaa hakua ”{query}”. Kokeile lyhyempää sanaa.",
      hint: "Nuolilla liikut, Enter avaa, Esc sulkee."
    },
    sections: { Today: "Tänään", Money: "Raha", Home: "Koti", Data: "Tiedot", Admin: "Ylläpito", More: "Lisää" },
    pages: {
      "/": "Nyt",
      "/overview": "Yleiskuva",
      "/operating-picture": "Tilannekuva",
      "/briefing": "Aamukatsaus",
      "/cashflow": "Rahavirrat",
      "/wallboard": "Seinätaulu",
      "/console": "Valvontakonsoli",
      "/reports": "Raportit",
      "/budgets": "Budjetit",
      "/loans": "Lainat",
      "/costs": "Kustannukset",
      "/scenarios": "Skenaariot",
      "/utilities": "Sähkö ja vesi",
      "/homelab": "Kotipalvelin",
      "/sources": "Lähteet",
      "/upload": "Tuo tiedosto",
      "/onboarding": "Käyttöönotto",
      "/runs/changes": "Historia",
      "/runs": "Ajot",
      "/review": "Tarkistettavat",
      "/control": "Hallinta",
      "/control/catalog": "Hallinta: luettelo",
      "/control/execution": "Hallinta: ajot",
      "/control/policies": "Hallinta: säännöt",
      "/control/packs": "Hallinta: lisäosat",
      "/control/freshness": "Hallinta: tietojen tuoreus",
      "/control/lineage": "Hallinta: tietojen alkuperä",
      "/control/confidence": "Hallinta: luotettavuus",
      "/control#users": "Hallinta: käyttäjät",
      "/control#service-tokens": "Hallinta: palvelutunnukset",
      "/first-answer": "Ensimmäinen vastaus",
      "/retro": "Retro-näkymä"
    }
  },

  soFar: (month) => `${capital(FI_MONTHS[monthOf(month)])} tähän mennessä`,
  moneyIn: "tuloja",
  moneyOut: "menoja",
  inCurrency: (currency) => `Summat: ${currency}.`,
  otherCurrency: (currency) => `Näytä ${currency}`,
  nothingKnownMonth: "Mitään ei ole tiedossa.",
  net: (amount, sign, partial) => {
    const text = sign === 0 ? "tuloja ja menoja oli yhtä paljon" : sign < 0 ? `menoja oli ${amount} enemmän kuin tuloja` : `tuloja oli ${amount} enemmän kuin menoja`;
    return `${partial ? `Sikäli kuin tiedetään, ${text}` : capital(text)}.`;
  },
  movesOut: "Siirrot omien tilien välillä eivät ole mukana.",
  versusAll: (to, now, previousTo, then, stops) =>
    `${stops ? `Kaikki tilit ovat tiedossa ${to} asti. Siihen mennessä menoja oli ${now}` : `Menoja oli ${to} mennessä ${now}`}. ${previousTo} mennessä niitä oli ${then}.`,
  versusSome: (names, to, now, previousTo, then) =>
    `${names.length > 1 ? "Tileiltä" : "Tililtä"} ${fiAnd(names)} menoja oli ${to} mennessä ${now}. ${previousTo} mennessä niitä oli ${then}.`,
  notAllKnown: (month) => `Kaikkia tilejä ei tunneta koko ${FI_MONTHS[monthOf(month)]}n ajalta`,
  aboutAccounts: "Tilit",
  allWhole: "Kaikilta tileiltä koko kuukausi on tiedossa.",
  accountWhole: (name) => `${name}: koko kuukausi tiedossa.`,
  accountToToday: (name) => `${name}: tiedossa tähän päivään asti.`,
  accountFrom: (name, from) => `${name}: tiedossa ${from} alkaen.`,
  accountTo: (name, to, rows) => `${name}: tiedossa ${to} asti${rows ? " tapahtumien perusteella" : ""}.`,
  accountBetween: (name, from, to, rows) => `${name}: tiedossa ${from} alkaen ${to} asti${rows ? " tapahtumien perusteella" : ""}.`,
  accountNone: (name, month, to, rows) =>
    `${name}: ${inMonth(month)} ei mitään${to ? `, tiedossa ${to} asti${rows ? " tapahtumien perusteella" : ""}` : ""}.`,
  previousMonth: "Edellinen",
  nextMonth: "Seuraava",
  week: "Viikko",
  calendar: (month) => `${capital(FI_MONTHS[monthOf(month)])} ${month.slice(0, 4)}`,
  amountsIn: (currency) => `summat: ${currency}`,
  partly: (names) => `Vain osa tiedossa: ${fiAnd(names)} ${names.length > 1 ? "puuttuvat" : "puuttuu"}.`,
  none: "Ei tiedossa.",
  later: "Ei vielä.",
  noPayments: "Ei maksuja.",
  noPaymentsKnown: "Tiedossa olevilla tileillä ei maksuja.",
  onlyMoves: "Vain siirto omien tilien välillä.",
  today: "Tänään",
  saysIn: (amount) => `tuloja ${amount}`,
  saysOut: (amount) => `menoja ${amount}`,
  key: {
    label: "Merkkien selitykset",
    in: "Tulo",
    out: "Meno",
    over: "Ei mahdu, summa kirjoitettu",
    small: "Pieni summa",
    move: "Vain siirto omien tilien välillä",
    today: "Tänään",
    holiday: "Sunnuntai tai pyhäpäivä",
    all: "Tiedossa",
    some: "Jokin tili puuttuu",
    none: "Ei tiedossa",
    later: "Ei vielä",
    chosen: "Valittu päivä"
  },
  rows: (count) => `Kaikki ${count} riviä`,
  ownMove: "siirto omien tilien välillä",
  noRowsFrom: (names) => `Ei rivejä: ${fiAnd(names)}.`,
  notKnownLabel: "Ei tiedossa:",
  missing: (name, { knownTo, rows, knownFrom }) =>
    knownTo ? `${name}, tiedossa ${knownTo} asti${rows ? " tapahtumien perusteella" : ""}.` : knownFrom ? `${name}, tiedossa ${knownFrom} alkaen.` : `${name}.`,
  dayNone: "Tältä päivältä ei tunneta yhtään tiliä.",
  dayLater: "Tämä päivä ei ole vielä käsillä.",

  months: "Viimeiset 12 kuukautta",
  inUnit: (currency) => `summat: ${currency}`,
  inAbove: "Tulot viivan yllä",
  outBelow: "Menot sen alla",
  inRow: "Tulot",
  outRow: "Menot",
  accountsRow: "Tilit",
  briefAccounts: "Tilit",
  so: "nyt",
  of: "/",
  notKnown: "ei tiedossa",
  monthsHelp: "Paina kuukautta, niin sen kalenteri avautuu. Viimeinen rivi kertoo, monelta tililtä kuukauden jokainen tähänastinen päivä on tiedossa.",
  monthsCut: "Katkaistu pylväs ei mahdu kuvaan: sen summa lukee alla.",
  monthsDots: "Pisteellinen kuukausi: mitään ei ole tiedossa.",
  partlyShort: "osin",

  questions: (count) => `${count} ${count === 1 ? "kysymys" : "kysymystä"} sinulle`,
  isItYours: (ends) => `Onko numeroon ${ends} päättyvä tili sinun?`,
  paymentsMatch: (count, payee, total, account) =>
    `${count} ${count === 1 ? "maksu" : "maksua"} saajalle ${payee} (${total}) ${count === 1 ? "näkyy" : "näkyvät"} tulona tilillä ${account}.`,
  twice: "Jos tili on sinun, sama raha lasketaan kahdesti, kunnes kerrot sen.",
  yes: (account) => `Kyllä, se on ${account}`,
  no: "Ei, se on jonkun muun",

  emptyTitle: "Mitään ei ole vielä tiedossa",
  emptyLead: "Yhtään pankin tiedostoa ei ole tuotu. Tuo yksi tiedosto pankistasi, niin kalenteri täyttyy.",
  emptyReader: "Yhtään pankin tiedostoa ei ole tuotu. Pyydä jotakuta, joka voi tuoda sen.",
  bringFile: "Tuo tiedosto",
  noneCountsTitle: "Yksikään pankin tiedosto ei ole nyt mukana",
  noneCountsLead: "Yhtään tuotua pankin tiedostoa ei lasketa mukaan. Historiasta näet, mitä niille on tehty.",
  seeHistory: "Näytä historia",
  newestOf: (shown, total) => `Näytetään ${shown} uusinta riviä, yhteensä ${total}.`,
  daysChange: "Jotkin päivät muuttuvat, mutta yhdenkään kuukauden summa ei muutu.",
  changedLine: (label, now, before) => `${label}: nyt ${now}, aiemmin ${before}.`,
  price: (value) => priceList("fi-FI", value),
  refusal: (reason, blockedByRunId) =>
    reason === "needs_answers"
      ? "Mitään ei muutettu: osa tapahtumista voi olla jo toisessa tiedostossa. Kerro ensin, mitkä ovat samoja."
      : reason === "unreadable"
      ? blockedByRunId
        ? "Mitään ei muutettu: aiemman tuonnin tallennettua tiedostoa ei voi lukea, joten ei voida tietää, laskettaisiinko tapahtumia kahdesti."
        : "Mitään ei muutettu: tämän tuonnin tallennettua tiedostoa ei voi lukea."
      : blockedByRunId
        ? "Mitään ei muutettu: samat tapahtumat ovat jo toisessa tiedostossa, joten ne laskettaisiin kahdesti."
        : null,
  files: {
    minio: "Jos käytit aiemmin MinIO- tai S3-tallennusta, kopioi tiedostot vanhalta levyltä:",
    guide: "näin kopioit ne",
    restore: "Muussa tapauksessa palauta tiedostot varmuuskopiosta.",
    readNow: ["Tiedoston", "tallennettua versiota ei voitu silloin lukea. Nyt sen voi lukea: yritä uudelleen."],
    earlier: [
      "Aiemman tuonnin",
      "tallennettua tiedostoa ei voi lukea. Siksi ei voida tietää, laskettaisiinko tapahtumia kahdesti, eikä mitään muutettu. Palauta tiedosto paikalleen ja yritä uudelleen:"
    ],
    lastResort:
      "Viimeinen keino, vain jos tiedosto on lopullisesti poissa tai oli alun perin väärä: peru kyseinen tuonti. Sen tuomat tiedot poistuvat luvuistasi, eikä sitä voi kumota ilman luettavaa tiedostoa.",
    takeBackForever: "Peru tuonti, jota ei voi kumota"
  },

  historyTitle: "Historia",
  historyLead: "Jokainen tiedosto ja jokainen vastaus tileistä, uusin ensin.",
  ownError: {
    answered: "Tähän on jo vastattu.",
    changed: "Tämä on jo muutettu.",
    gone: "Tästä maksusta ei ole enää kysymystä.",
    failed: "Tallennus ei onnistunut. Yritä uudelleen."
  },
  otherMonths: (n) => (n === 1 ? "Myös 1 muu kuukausi muuttui" : `Myös ${n} muuta kuukautta muuttui`),
  updating: "Kalenteria päivitetään. Lataa sivu hetken päästä uudelleen.",
  unread: "Kalenteria ei voitu ladata. Yritä lataamalla sivu uudelleen.",
  answersUnread: "Vastauksiasi tileistä ei voitu ladata, joten niitä ei näy luettelossa. Lataa sivu uudelleen.",
  questionsUnread: "Tilejäsi koskevia kysymyksiä ei voitu ladata. Lataa sivu uudelleen.",
  historyEmpty: "Mitään ei ole vielä tapahtunut",
  historyEmptyLead: "Jokainen tiedosto ja vastaus saa tähän oman rivin.",
  allRuns: "Kaikki ajot, myös hylätyt tiedostot",
  action: { imported: "Tuotu", taken_back: "Peruttu", brought_back: "Palautettu" },
  answer: { answered: "Vastattu", taken_back: "Vastaus peruttu", brought_back: "Vastaus palautettu" },
  answerIs: (own, account) => (own ? `Tili on sinun: ${account}.` : "Tili on jonkun muun."),
  aboutEnding: (ends, payee) => `Numeroon ${ends} päättyvä tili${payee ? ` (${payee})` : ""}`,
  by: (actor) => `Tekijä: ${actor}`,
  byUnknown: "Tekijää ei silloin tallennettu.",
  account: (names) => `${names.length > 1 ? "Tilit" : "Tili"}: ${fiAnd(names)}`,
  isTakenBack: "Peruttu. Se ei ole enää mukana missään.",
  details: "Lisätiedot",
  takeBack: "Peru tuonti",
  bringBack: "Palauta",
  takeBackThe: "Peru tuonti…",
  bringBackThe: "Palauta…",

  changeTitle: (takeBack, file) => `${takeBack ? "Peru tuonti" : "Palauta"}: ${file}`,
  fileKept: "Tiedosto säilyy, ja voit palauttaa sen.",
  fileUnreadable: "Tallennettua tiedostoa ei voi lukea, joten tätä ei voi kumota, ellei tiedostoa saada takaisin.",
  cantNow: "Sitä ei voi nyt palauttaa.",
  countsAgain: "Sen rivit tulevat taas mukaan, ja voit perua tuonnin uudelleen.",
  tryFirst: "Kokeile ensin näitä:",
  putBack: "Palauta tiedosto paikalleen ja yritä uudelleen:",
  storedUnreadable: "Toisen tuonnin tallennettua tiedostoa ei voi lukea, joten mitään ei voi vielä palauttaa.",
  takeFirst: (file) => `Peru ensin tuonti ${file}, sitten voit palauttaa tämän.`,
  takeThat: (file) => `Peru tuonti ${file}`,
  will: "Mikä muuttuu",
  figure: "Luku",
  now: "Nyt",
  after: "Jälkeen",
  noChange: "ei muutosta",
  nothingChanges: "Summat pysyvät samoina.",
  monthIn: (month) => `${capital(FI_MONTHS[monthOf(month)])} ${month.slice(0, 4)}, tulot`,
  monthOut: (month) => `${capital(FI_MONTHS[monthOf(month)])} ${month.slice(0, 4)}, menot`,
  headline: (label) =>
    label
      .replace(/^Budget for (\d{4}-\d\d)$/, (_, month) => `Budjetti, ${FI_MONTHS[monthOf(month)]} ${month.slice(0, 4)}`)
      .replace(/^Subscriptions per month$/, "Tilaukset kuukaudessa")
      .replace(/^Left to pay on loans$/, "Lainoja maksamatta")
      .replace(/ from (\d{4}-\d\d-\d\d)$/, (_, day) => `, ${fiDay(day)}${day.slice(0, 4)} alkaen`),
  goAway: (n) => `${n} ${n === 1 ? "rivi poistuu" : "riviä poistuu"}.`,
  comeBack: (n) => `${n} ${n === 1 ? "rivi palaa" : "riviä palaa"}.`,
  replaced: (n, takeBack) => `${n} ${n === 1 ? "rivi saa" : "riviä saa"} ${takeBack ? "toisen tiedoston" : "tämän tiedoston"} arvon.`,
  unchanged: (n) => `${n} ${n === 1 ? "rivi pysyy ennallaan, koska se on" : "riviä pysyy ennallaan, koska ne ovat"} myös toisessa tiedostossa.`,
  notAll: (month, names) => `${month}: kaikkia päiviä ei tunneta näiltä tileiltä: ${fiAnd(names)}.`,
  leaves: (names) =>
    `${names.length > 1 ? "Tilit" : "Tili"} ${fiAnd(names)} ${names.length > 1 ? "poistuvat" : "poistuu"} kalenterista. Päiviä ei enää tarkisteta ${names.length > 1 ? "niiden" : "sen"} osalta, joten päivä voi näyttää tunnetulta ilman ${names.length > 1 ? "niitä" : "sitä"}.`,
  joins: (names) => `${names.length > 1 ? "Tilit" : "Tili"} ${fiAnd(names)} ${names.length > 1 ? "palaavat" : "palaa"} kalenteriin, ja päivät tarkistetaan taas myös ${names.length > 1 ? "niiden" : "sen"} osalta.`,
  left: (names) =>
    `${names.length > 1 ? "Tilit" : "Tili"} ${fiAnd(names)} ${names.length > 1 ? "eivät ole" : "ei ole"} enää kalenterissa, eikä päiviä tarkisteta ${names.length > 1 ? "niiden" : "sen"} osalta.`,
  hatched: (n, leave) => `Viivoitettu: mitä ${leave ? "poistuisi" : "palaisi"} ${n} päivältä.`,
  hatchedKey: "Tästä tiedostosta",
  leaveIt: "Jätä ennalleen",
  decideShared: "Katso yhteiset tapahtumat",
  takenBackTitle: "Tuonti peruttu",
  broughtBackTitle: "Palautettu",
  waiting: (files, n) =>
    files === 1
      ? `Tiedosto odottaa sinua: sen ${n} ${n === 1 ? "tapahtuma ei ole" : "tapahtumaa eivät ole"} vielä mukana.`
      : `${files} tiedostoa odottaa sinua: niiden ${n} tapahtumaa eivät ole vielä mukana.`,
  recounted: (n) => (n === 1 ? "1 tapahtuma lasketaan päivityksen jälkeen eri tavalla." : `${n} tapahtumaa lasketaan päivityksen jälkeen eri tavalla.`),
  seeWhy: "Katso mitkä ja miksi",
  undecided: (n) => (n === 1 ? "1 tapahtuma on ehkä kahdessa tiedostossa ja voi olla laskettu kahdesti." : `${n} tapahtumaa on ehkä kahdessa tiedostossa ja voi olla laskettu kahdesti.`),
  decide: "Ratkaise",
  noLonger: (file) => `${file} ei ole enää mukana missään.`,
  again: (file) => `${file} on taas mukana.`,
  follows: "Luvut päivittyvät hetken kuluttua.",
  monthIs: (month, moneyIn, out) => `${month}: nyt tuloja ${moneyIn} ja menoja ${out}.`,
  monthWas: (moneyIn, out) => `Aiemmin tuloja oli ${moneyIn} ja menoja ${out}.`,
  monthUnknown: (month) => `${month}: mitään ei ole nyt tiedossa.`,
  keptInHistory: "Tiedosto säilyy. Voit palauttaa sen milloin vain.",
  see: (month) => `Näytä ${FI_MONTHS[monthOf(month)]}`,
  seeNow: "Näytä kalenteri",
  toHistory: "Takaisin historiaan"
};

export const TEXTS = { en, fi };

/** The language of a page, and links that keep a ?lang= that was asked for. */
export function textsFor(searchParams) {
  const t = TEXTS[pickLanguage(searchParams)];
  const asked = LANGUAGES.includes(searchParams?.lang) ? searchParams.lang : null;
  const href = (path) => {
    if (!asked) return path;
    const [before, hash] = path.split("#");
    return `${before}${before.includes("?") ? "&" : "?"}lang=${asked}${hash ? `#${hash}` : ""}`;
  };
  return { t, href, asked };
}
