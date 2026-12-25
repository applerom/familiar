# Historical context for a life

Start with a dated act, a photograph, a change of address, or a gap between two known records. Write down who is in it, where the source puts them, the original date and the question that would change the next search. Run `familiar pack timeline --lenses` to see the questions and source families. The existing regional and everyday collections participate. A family can also select the bundled `world-history` pack in its region list.

To lay a place year by year before any fate is examined, follow
[the chronicle of a land](land-chronicle.md). A card or a series may carry
`item` naming an entry of `regions/chronicle-programme.toml`.

## Run a comparison

```text
familiar pack timeline --person PERSON --land LAND --from 1890 --to 1910
familiar pack timeline --line LINE --from 1903-04 --lens faith --lens records
familiar pack timeline --land LAND --from 1903-04-15 --group workers --json
familiar pack timeline --feed FEED --page PAGE --json
```

A year covers that whole year, a month covers its actual days and a day selects that date. Dates for comparison use the Gregorian calendar. Preserve the wording, style and precision of the original in the card. A festival, an uncertain birth, a decade and a minute timed at an observatory carry different precision. Give a same-day event its place and, when needed, the observer's time scale. An adoption date, a law taking effect and the first known local application can have three different dates.

A person query reads the working tree, including spousal events and the citation on each entry. An explicitly dated Julian or Gregorian tree day can be compared at day precision. Other tree dates carry their original wording and a year band. An exact place alias curated by the family can locate an entry. An empty or ambiguous place stays open. Use an explicit land for a new place. A route into another country is its own place of comparison. The related territories declared on a land apply one step at a time.

## Look for an explanation

1. **Start at the smallest scale.** Keep the parish boundary, settlement, urban address, workplace or stretch of road that the source actually covers. Mark the administrative or confessional authority at that date. A regional comparison needs a way to reach that place.
2. **Ask when the mechanism could act.** Find the date it started, the people eligible or exposed, and the date of the family event. A later order can eliminate one proposed explanation for an earlier petition. A school plan, opening, pupil roll and adult recollection answer different questions.
3. **Check a competing explanation.** A road may have made a marriage journey possible. A witness, residence, bride's home parish or employment contract can distinguish the reasons. Ask also which documents people could leave, whose records survived and whether an index includes that village.
4. **For a rise or fall, establish coverage first.** Use comparable years and localities, the same event definition, denominators where available and independent series. Distinguish baptism from birth, civilian from military registers, calendar years from a book that opens mid-year, and indexed entries from unique people. A symptom on one death act can guide a search for a health report.
5. **Leave a discriminating search.** Name the office, collection, book, date range, geographic unit and field that would distinguish two accounts. Record how much has been read. When the evidence rules out an explanation, keep the dated comparison for the next researcher.

The JSON output gives the matched cards, scope, precision, citations and coverage by lens. `parallels` groups simultaneous or overlapping items around an individual event's own land. It retains the geographic distance in scope and any common documented group tags. `comparisons` checks links explicitly chosen by a researcher, including candidates earlier or later than the query window. Both are research leads. Identity, kinship and personal exposure each require their own evidence.

## Reusable starting collections

| Question | Broad source | Local evidence that can settle it |
| --- | --- | --- |
| Could the sky event be seen? | [NASA eclipse catalogs](https://eclipse.gsfc.nasa.gov/SEcat5/SE1701-1800.html) give the event and track. | Observer at known coordinates, time standard, local cloud report. |
| What weather was measured? | [NOAA GHCN-Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily) gives station observations. Stations differ in variables and years. | Operating station's history, units, observation time, distance and elevation, or a dated local witness. |
| Where did a natural disaster occur? | [Smithsonian Global Volcanism Program](https://volcano.si.edu/) gives eruption histories and their locations. | Local crop prices, harvest registers, flood levels, relief payments or damage estimates. |
| When and where was an armed conflict recorded? | [UCDP downloads](https://ucdp.uu.se/downloads/) separate state-based annual series from event-level data. The modern series have defined starting dates. | Dated war diary, requisition roll, evacuation route, civilian claim, or service file. For earlier centuries use contemporary collections. |
| Is the apparent mortality cluster comparable? | [WHO Mortality Database](https://www.who.int/data/data-collection-tools/who-mortality-database) begins in 1950 and uses national registration systems. | Parish or civil causes, local health returns, population at risk and missing books for the actual years. |
| Did a rule or service reach a household? | Treaties, statutes and official bulletins date the decision. [UPU institutional history](https://www.upu.int/en/Universal-Postal-Union/About-UPU/History) is an example. | Territorial scope, implementing order, local timetable, subscriber ledger, bill, stamped letter, named court decision or deed. |

For a criminal case distinguish complaint, investigation, judgment and release. For a religious change distinguish the building, the institution, affiliation of a settlement and a person's own practice. For migration distinguish permission, departure, arrival, residence and motive. Keep these stages in separate cards when the evidence dates them separately.

## Gather everyday life

Look by land and decade for the detail a reader might stop at. What did
a day's wage buy? How did a letter arrive? Use period sources and objects
and record people, years, locator and claim status. In `today` estimate a
child's equivalent with the arithmetic or say why no comparison works.
Give an image with holder and rights or say a drawing is needed.

Send [Q8 cards](../regions/CONTRACT.md#everyday-life-bank-q8) across themes
to the pack keeper. Generalities, tragedies offered as curiosities and
family-specific findings stay out of the shared bank. Keep personal
findings in the family's private timeline and corpus.

## Choose a scene

A land may also declare `measurements = ["observations.toml"]`. Each
`[[series]]` supplies an id, title, unit, place (`where`), source (`basis`),
limits (`holds`), a list of lenses, optional groups, and a `values` table
with quoted ISO day, month or year keys and numeric values. A query returns
the observations overlapping its window for the selected or linked lands.
Keep the survey's actual precision, units, base period and missing years.
A monthly or annual value returned in a day query retains its month or year.
The numerical series describe a place. A dated family document or an explicit
land selects it. For a household income, record the person and reference year
on their own sourced card. The lens coverage counts dated cards separately.

The bank feeds the scenarist. It does not write the page. A researcher who finds a dated fact adds the card and stops there, because a find placed straight into the telling turns the page into a report of what was found. The scenarist asks of each card in the page's window which person of the tree it touches and what it changes in how the family understands that person's choice or day. One force of the time is usually enough for a page.

Read the page aloud as a relative would tell it to a grandchild. A list of sewing machines on sale tells us little about the dressmaker. The local shop's offer to take a deposit and let her pay from her first orders could explain how she set up on her own. Look for who stood surety and what happened when work ran short. A card that only shows the time existed, such as a directory entry, a price from another town or a second view of the same ceremony, goes to More with its picture. A curious reader can open it there and the telling stays a story.

Run `--feed FEED` for all studio pages, or add `--page` with a page ID or number. The title sets the years and `gen: where=…` sets the places. Dated events of the page's people fill in a missing window or place. The result lists the page's lands and their declared comparison lands. It marks a card or series point as used when the page's papers or More cite its source, record or ID. A series point can be cited as `LAND/SERIES#YYYY-MM`. Put an optional `- turns:` sentence on a card to say whose day or choice the fact helps explain. The page view places it first and shows which cards are tied to no fate. Most stay so: the bank is the scenarist's source, and a page takes from it only what explains a turn in a person's life ([the chronicle of a land](land-chronicle.md)).

Run `--line LINE` once for the shared window of a family in several lands. It groups the cards, measurements, dated tree events and dated documents attached to the line's people by land, with their citations. Line membership comes from the working tree's clan names and the people named on the line's cards. One year in two houses of the same family is often a page of its own.

Keep the sourced observations in the bank even when a chapter uses only one. In the adult telling choose the detail that changes our understanding of the people or their choices. Give the child a visible action, object or question supported by the same source. The existing More layer holds a calendar conversion, a count, alternative readings or an unresolved file request. This uses the established two readings. It needs no third edition. Leave a sparse passage short when the only connection is the century.
