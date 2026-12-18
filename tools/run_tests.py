#!/usr/bin/env python3
"""Tests of the knowledge model: saturates vocabularies + knowledge graph with src/rules/rules.pie (using the small
interpreter tools/pie.py, equivalent to loading the rules in GraphDB), then checks coverage, SHACL pre-conditions,
the six competency questions and a few derived facts.  Usage: python3 tools/run_tests.py [--json tests/results.json]"""
import glob, json, pathlib, re, sys, time
from rdflib import Graph, RDF, RDFS, OWL, URIRef
import pyshacl
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pie
ROOT = pathlib.Path(__file__).resolve().parent.parent; SRC = ROOT / 'src'
SH = 'http://www.w3.org/ns/shacl#'
def load(files):
    g = Graph()
    for f in files: g.parse(f)
    return g
def short(x):
    x = str(x)
    if x.endswith('#this'): x = x[:-5]
    return re.sub(r'^.*[#/]', '', x)
def validate(g, shapes):
    conforms, rep, _ = pyshacl.validate(g, shacl_graph=shapes, inference='none', advanced=False)
    out = [(short(rep.value(r, URIRef(SH + 'focusNode'))), str(rep.value(r, URIRef(SH + 'resultMessage'))), short(rep.value(r, URIRef(SH + 'value'))) if rep.value(r, URIRef(SH + 'value')) else '')
           for r in rep.subjects(RDF.type, URIRef(SH + 'ValidationResult'))]
    return conforms, sorted(out, key=lambda x: (x[1], x[0]))
voc = sorted(glob.glob(str(SRC / 'voc/*.ttl'))); rules_text = (SRC / 'rules/rules.pie').read_text()
kgf = [str(SRC / 'kg.ttl'), str(SRC / 'itm.ttl')]
res = {}
# ---- coverage of the vocabulary by kg.ttl (asserted triples only)
onto = load(voc); kg = load(kgf)
classes = {c for c in onto.subjects(RDF.type, OWL.Class) if isinstance(c, URIRef)}
props = {p for t in (OWL.ObjectProperty, OWL.DatatypeProperty) for p in onto.subjects(RDF.type, t)}
mc, mp = sorted(classes - set(kg.objects(None, RDF.type))), sorted(props - set(kg.predicates()))
res['coverage'] = {'classes': len(classes), 'properties': len(props), 'uncovered_classes': [short(c) for c in mc], 'uncovered_properties': [short(p) for p in mp]}
print(f'coverage: {len(classes)-len(mc)}/{len(classes)} classes, {len(props)-len(mp)}/{len(props)} properties; missing: {[short(c) for c in mc]} {[short(p) for p in mp]}')
# ---- reasoning
g = load(voc + kgf + [str(SRC / 'kg-allen.ttl')]); n0 = len(g); t0 = time.time()
pie.saturate(g, rules_text, verbose=True); print(f'{n0} asserted -> {len(g)} triples after rules.pie ({time.time()-t0:.1f}s)')
shapes = load([str(SRC / 'rules/constraints.ttl')])
ok, viol = validate(g, shapes); res['valid'] = {'conforms': ok, 'violations': viol}; print('valid scenario conforms:', ok, viol)
gv = load(voc + kgf + [str(SRC / 'kg-allen.ttl'), str(ROOT / 'tests/kg-violations.ttl')]); pie.saturate(gv, rules_text)
ok2, viol2 = validate(gv, shapes); res['faulty'] = {'conforms': ok2, 'violations': viol2}; print('faulty scenario conforms:', ok2)
for v in viol2: print('  ', v)
# ---- competency questions
cqs = {}
for name, params in {'cq1': ['2026-12-01T08:00:00Z', '2026-12-01T08:20:00Z'], 'cq2': [None], 'cq3': [None], 'cq4': [None], 'cq5': [None], 'cq6': [None]}.items():
    text = (SRC / f'queries/{name}.rq').read_text(); cqs[name] = {'query': text, 'runs': []}
    for p in params:
        r = g.query(text.replace('%T%', p) if p else text); rows = sorted([short(v) if v is not None else '' for v in row] for row in r)
        cqs[name]['runs'].append({'param': p, 'vars': [str(v) for v in r.vars], 'rows': rows}); print(name, p or '', [str(v) for v in r.vars]); [print('   ', x) for x in rows]
res['cqs'] = cqs
# ---- derived facts
EX, KG = 'https://example.org/ind/example#', 'https://ci.mines-stetienne.fr/kg/itmfactory/'
EV, IT, MONT = 'https://example.org/ind/events#', 'https://example.org/ind/itineraries#', 'http://purl.org/machine/ontology/'
def has(s, p, o): return (URIRef(s), URIRef(p), URIRef(o)) in g
chk = {
 'head-on legs cross (leg1, leg3)': has(EX+'leg1', IT+'crosses', EX+'leg3'),
 'legs crossing at an intermediate place (leg2, leg4)': has(EX+'leg2', IT+'crosses', EX+'leg4'),
 'crossing implies overlap, and overlap is symmetric': has(EX+'leg4', IT+'overlapsWith', EX+'leg2'),
 'AGV1 and the APAS arm are co-located': has(EX+'agv1', EV+'coLocatedWith', KG+'bosch-apas#this'),
 'a machine with a move capability is a mobile machine (agv2)': has(EX+'agv2', str(RDF.type), MONT+'MobileMachine'),
 'cable output->input gives direct downstream (VL10 -> DX10)': has(KG+'vl10#this', MONT+'hasDirectDownstream', KG+'dx10#this'),
 'downstream + connection makes the points areas (DX10 side port)': has(KG+'dx10#this', MONT+'hasOutputArea', EX+'dx10-portB'),
 'moving while holding carries the object (leg2 carries gripper1)': has(EX+'leg2', EV+'carries', EX+'gripper1'),
 'a release makes the object available': has(EX+'release1', EV+'makesAvailable', EX+'gripper1'),
 'pick1 precedes leg2 (Allen before or meets)': has(EX+'pick1', EV+'precedes', EX+'leg2'),
 'junction is a sub-part of Espace Fauriel (RCC chain)': has(EX+'Junction', 'https://example.org/ind/places#subPartOf', EX+'EspaceFauriel'),
 'storage zone is disconnected from the delivery dock (RCC)': has(EX+'StorageZone', 'https://purl.org/region/rcc8/dc', EX+'DeliveryDock'),
}
# composition test: remove one stated Allen fact and check that the rules re-derive it
BEF = URIRef('http://www.w3.org/2006/time#intervalBefore'); fact = (URIRef(EX+'i-pick1'), BEF, URIRef(EX+'i-leg4'))
g3 = load(voc + kgf + [str(SRC / 'kg-allen.ttl')]); assert fact in g3; g3.remove(fact); assert fact not in g3
pie.saturate(g3, rules_text); chk['Allen composition re-derives a removed fact (pick1 before leg4)'] = fact in g3
res['checks'] = chk
for k, v in chk.items(): print('OK  ' if v else 'FAIL', k)
if '--json' in sys.argv: pathlib.Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(res, indent=1))
