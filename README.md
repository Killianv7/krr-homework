# Modelling industrial robot environments (KRR homework)

Team: Killian Vialette and Rishi Kessavdjee Djouma

## Structure

```
doc/                     documentation, one page per module (open doc/index.html)
  time/ space/ itineraries/ events/ machines/ capabilities/
src/
  voc/                   vocabularies (Turtle)
    allen.ttl            Allen interval algebra (13 relations, inverses, compositions)
    rcc.ttl              RCC8 (starter file + axioms)
    places.ttl           place hierarchy and spatial relations built on RCC8
    itineraries.ttl      itineraries, legs, overlap / crossing relations
    events.ttl           events, actions, states (location, holding)
    mont.ttl             machines, robots, connections (starter file + extensions)
    cap.ttl              capabilities = functions (starter file + extensions)
  rules/
    rules.pie            all deductive rules, GraphDB format (single file)
    constraints.ttl      SHACL constraints: pre-conditions of actions (optional validation)
  kg.ttl                 knowledge graph instantiating every class and property
  kg-allen.ttl           Allen relations known between the intervals of kg.ttl
  itm.ttl                the IT'm Factory production line graph (unchanged, given file)
  queries/cq1..cq6.rq    the six competency questions (SPARQL)
tests/kg-violations.ttl  faulty facts used to check the constraints
tools/                   test scripts (run_tests.py, pie.py)
AI_USAGE.md              declaration of AI usage
```

## Using it in GraphDB

1. Create a repository with **Ruleset: Custom** and select `src/rules/rules.pie`.
2. Import `src/voc/*.ttl`, `src/kg.ttl`, `src/kg-allen.ttl` (and `src/itm.ttl`).
3. Run the queries of `src/queries/` (`cq1.rq` has a placeholder `%T%` for the time instant, e.g. `2026-12-01T08:00:00Z`).

`rules.pie` is self-contained (it includes the RDFS/OWL rules it needs), so no other ruleset has to be combined with it.

## Main modelling choices

* **Allen relations use the W3C Time IRIs** (`time:intervalBefore`...). Intervals are `time:ProperInterval`; dates (`allen:start`, `allen:end`) are optional. Rules work on the relations, not on dates, because GraphDB rules cannot compare dates and the use case says that we often know only the relative order of events.
* **Pre-conditions are constraints, post-conditions are rules.** Pre-conditions (a robot must have picked before releasing, no double pick, presence at the place of the pick, a move starts at its start place and ends at its destination...) are SHACL constraints. Post-conditions (a robot that holds an object during a move carries it; a release makes the object available) are rules.
* **Rules cannot create resources**, so the location and holding states that result from picks, moves and releases are stated in `kg.ttl` (they were derived once by the rules we first wrote in SPARQL, then written down); the rules derive the relations between events (`ev:carries`, `ev:makesAvailable`, `ev:precedes`, ...).
* **Itinerary conflicts**: legs of different agents that intersect in time and use places that share space *overlap*; legs that swap their endpoints, or traverse places that share space, *cross*.
* The example uses the machines of the IT'm Factory graph (VL10, DX10, XY10, Bosch APAS).


## Tests

```
pip install -r requirements.txt
python3 tools/run_tests.py
```

The script saturates the vocabularies and the knowledge graph with `rules.pie`, checks that `kg.ttl` instantiates all classes and properties, validates the constraints on the valid and on the faulty scenario, runs the six competency questions and checks derived facts. `tools/pie.py` is a small interpreter of the `.pie` format that we wrote to test the rules.


