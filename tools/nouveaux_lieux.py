#!/usr/bin/env python3
"""Prépare un fichier Excel de nouveaux lieux, au format de l'onglet Lieux, à coller dans le Google Sheet.

Usage : python3 tools/nouveaux_lieux.py lieux.json sortie.xlsx "Titre de l'onglet"
lieux.json : liste d'objets {Lieu, Type, Ville, Département, Capacité, Styles, Description,
             "Site ou page Facebook", "À vérifier", Latitude, Longitude, Source} (champs facultatifs sauf Lieu/Ville/Département).
Les lieux déjà présents dans data/lieux.csv (même nom et même département) sont ignorés ;
les nouveaux sont ajoutés à data/lieux.csv (copie locale de secours du site).
"""
import csv, json, re, sys, unicodedata
from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
H = ['Lieu', 'Type', 'Ville', 'Département', 'Pays', 'Adresse', 'Capacité', 'Taille', 'Styles', 'Description',
     'Site ou page Facebook', 'Statut', 'Source', 'Latitude', 'Longitude', 'À vérifier']


def n(s):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())


def main(src, out, titre):
    base = ROOT / 'data' / 'lieux.csv'
    have = {(n(r['Lieu']), r['Département']) for r in csv.DictReader(open(base, encoding='utf-8'))}
    rows = []
    for v in json.load(open(src, encoding='utf-8')):
        if (n(v['Lieu']), v['Département']) in have:
            print('déjà présent :', v['Lieu'])
            continue
        have.add((n(v['Lieu']), v['Département']))
        r = {k: str(v.get(k, '')) for k in H}
        r['Pays'] = r['Pays'] or 'FR'
        r['Statut'] = r['Statut'] or 'Actif'
        r['Source'] = r['Source'] or 'Recherche web'
        rows.append(r)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = titre[:31]
    ws.append(H)
    for r in rows:
        ws.append([r[k] for k in H])
    for c in ws[1]:
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='1A1714')
    pink = PatternFill('solid', fgColor='F8D7DA')
    for row in ws.iter_rows(min_row=2):
        if row[15].value:
            for c in row:
                c.fill = pink
    for col, w in zip('ABCDEFGHIJKLMNOP', [24, 16, 18, 8, 6, 10, 9, 8, 22, 50, 34, 8, 16, 9, 9, 10]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = 'B2'
    wb.save(out)
    with open(base, 'a', newline='', encoding='utf-8') as f:
        csv.DictWriter(f, fieldnames=H).writerows(rows)
    print(len(rows), 'nouveaux lieux')


if __name__ == '__main__':
    main(*sys.argv[1:4])
