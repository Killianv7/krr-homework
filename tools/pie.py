#!/usr/bin/env python3
"""Minimal forward-chaining interpreter for GraphDB-style .pie rule files (Prefices / Axioms / Rules, premises
'-----' conclusions, [Constraint x != y]). Only used to test src/rules/rules.pie without GraphDB."""
import re
from rdflib import URIRef, Graph, RDF

class Var(str): pass

def parse(text):
    pref = {}
    m = re.search(r'Prefices\s*\{(.*?)\}', text, re.S)
    for line in m.group(1).splitlines():
        mm = re.match(r'\s*(\w+)\s*:\s*(\S+)\s*$', line)
        if mm: pref[mm.group(1)] = mm.group(2)
    def term(tok):
        if tok.startswith('<') and tok.endswith('>'):
            inner = tok[1:-1]
            pre, _, loc = inner.partition(':')
            if pre in pref and not loc.startswith('//'): return URIRef(pref[pre] + loc)
            return URIRef(inner)
        return Var(tok)
    def triples(block, rules_mode=False):
        return [tuple(term(t) for t in l.split()) for l in block]
    axioms = []
    m = re.search(r'Axioms\s*\{(.*?)\}', text, re.S)
    if m: axioms = [tuple(term(t) for t in l.split()) for l in m.group(1).splitlines() if len(l.split()) == 3]
    body = re.search(r'Rules\s*\{(.*)\}\s*$', text, re.S).group(1)
    rules, cur = [], None
    for raw in body.splitlines():
        line = raw.strip()
        if not line: continue
        if line.startswith('Id:'):
            cur = {'id': line[3:].strip(), 'prem': [], 'cons': [], 'cs': [], 'mode': 'p'}; rules.append(cur); continue
        if line.startswith('-----'): cur['mode'] = 'c'; continue
        mm = re.match(r'\[Constraint\s+(\w+)\s*!=\s*(\w+)\s*\]', line)
        if mm: cur['cs'].append((Var(mm.group(1)), Var(mm.group(2)))); continue
        toks = line.split()
        assert len(toks) == 3, f'bad line in rule {cur["id"]}: {line}'
        cur['prem' if cur['mode'] == 'p' else 'cons'].append(tuple(term(t) for t in toks))
    return axioms, rules

def _walk(g, prem, b):
    if not prem: yield b; return
    def score(t): return sum(1 for x in t if not isinstance(x, Var) or x in b)
    i = max(range(len(prem)), key=lambda k: score(prem[k]))
    pat = prem[i]; rest = prem[:i] + prem[i+1:]
    sub = [(b.get(x) if isinstance(x, Var) else x) for x in pat]
    for tr in g.triples(tuple(sub)):
        nb = dict(b); ok = True
        for x, v in zip(pat, tr):
            if isinstance(x, Var):
                if x in nb and nb[x] != v: ok = False; break
                nb[x] = v
        if ok: yield from _walk(g, rest, nb)

def saturate(g, text, max_iter=50, verbose=False):
    axioms, rules = parse(text)
    for t in axioms: g.add(t)
    total = 0
    for it in range(max_iter):
        new = set()
        for r in rules:
            for b in _walk(g, r['prem'], {}):
                if any(b[x] == b[y] for x, y in r['cs']): continue
                for c in r['cons']:
                    tr = tuple(b[x] if isinstance(x, Var) else x for x in c)
                    if tr not in g: new.add(tr)
        for tr in new: g.add(tr)
        total += len(new)
        if verbose: print(f'  pie iteration {it+1}: {len(new)} new triples')
        if not new: break
    return total
