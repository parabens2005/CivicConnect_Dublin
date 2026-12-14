"""Complaint analytics by month and category."""
from flask import render_template
from operations import visible_rows
from collections import Counter

def install(app,require):
    @app.get('/trends')
    @require(('admin','officer'))
    def trends():
        rows=visible_rows(); months=Counter(r['created'][:7] for r in rows); cats=Counter(r['category'] for r in rows)
        return render_template('trends.html',months=sorted(months.items()),cats=sorted(cats.items()),total=len(rows),synthetic=sum(r['synthetic'] for r in rows))
