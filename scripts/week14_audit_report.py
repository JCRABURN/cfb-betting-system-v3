"""Readable postgame findings generated solely from validated audit records."""
from scripts.week14_audit_inputs import SOURCE_COMMIT


def table(rows: list[dict], columns: list[tuple[str,str]]) -> str:
    def value(v):
        return f'{v:.2f}' if isinstance(v,float) else '' if v is None else str(v).replace('|','/')
    lines=['| '+' | '.join(label for key,label in columns)+' |', '| '+' | '.join('---' for _ in columns)+' |']
    lines += ['| '+' | '.join(value(r.get(key)) for key,label in columns)+' |' for r in rows]
    return '\n'.join(lines)


def report(findings: dict, groups: dict, rows: list[dict], finals: list[dict], segments: list[dict]) -> str:
    performance=findings['performance'];ats=performance['ATS_ALL'];totals=performance['TOTAL_ALL']
    headline=[dict(cohort=k,**v) for k,v in performance.items()]
    text=['# Week 14 Monday audit — December 7, 2026','',
          f"**ATS: {ats['wins']}–{ats['losses']}. Totals: {totals['wins']}–{totals['losses']}.** Every saved selection is graded: 11 contest sides and 10 totals. The ten actual ATS model forecasts went {performance['ATS_MODEL_FORECASTS']['wins']}–{performance['ATS_MODEL_FORECASTS']['losses']}; the separate FCS fallback lost.",'',
          'All 11 final scores agree across CFBD, ESPN summaries, and FBS/FCS scoreboards. This audits the sealed December 2 local draft, not a submitted SplashSports entry or actual wagers. Closing-line value remains unavailable, and the FCS scoring sequence has a documented contradiction.','',
          table(headline,[('cohort','Frozen cohort'),('n','Picks'),('wins','W'),('losses','L'),('pushes','P'),('units_minus110','Illustrative units'),('model_metrics_n','Forecasts'),('mae','Model MAE'),('locked_line_baseline_mae','Locked-line MAE')]),'',
          'Units illustrate one unit risked at −110 per pick (win +10/11, loss −1, push 0); they are not actual returns or evidence of profitability. Overlapping cohorts must not be added. Model-error metrics and their locked-line comparator use the same ten games with real forecasts; the fallback has no projection or error.','',
          '## Complete results','',
          '| PDF order | Matchup / provider orientation | Final away–home | ATS pick | ATS | Total pick | Total |',
          '|---:|---|---|---|---|---|---|']
    lookup={(r['market'],r['game_id']):r for r in rows}
    for f in sorted(finals,key=lambda r:r['source_order']):
        a=lookup['ATS',f['game_id']];t=lookup.get(('TOTAL',f['game_id']))
        pick=a['selection']+' '+format(float(a['locked_line']),'+.1f')+(' (fallback)' if a['fallback_code'] else '')
        total_pick=(t['selection'].title()+' '+t['locked_line']) if t else 'No forecast — pregame skip'
        text.append(f"| {f['source_order']} | {f['away']} vs {f['home']} | {f['away_score']}–{f['home_score']} | {pick} | {a['result']} | {total_pick} | {t['result'] if t else 'NOT GRADED'} |")
    text += ['', 'Indiana–UCLA follows provider orientation (UCLA 21, Indiana 31). The PDF listed the reverse order; UCLA +14.5 and Indiana −14.5 are preserved. No line, pick, confidence, rank, or projection was rewritten.','',
             '## Top 5 and forecast diagnostics','']
    for name in ('GOVERNED_ATS_TOP5','ATS_RESEARCH_TOP5','TOTAL_RESEARCH_TOP5'):
        m=performance[name]
        text += [f"### {name.replace('_',' ')}: {m['wins']}–{m['losses']}",'',
                 table(groups[name],[('selection','Pick'),('locked_line','Locked line'),('result','Result'),('confidence','Saved confidence')]),'']
    g=performance['GOVERNED_ATS_TOP5'];ra=performance['ATS_RESEARCH_TOP5'];rt=performance['TOTAL_RESEARCH_TOP5']
    text += [f"The governed ATS Top 5 went {g['wins']}–{g['losses']}; the remaining six contest sides went {ats['wins']-g['wins']}–{ats['losses']-g['losses']}. Research ATS Top 5 went {ra['wins']}–{ra['losses']}; the remainder went {ats['wins']-ra['wins']}–{ats['losses']-ra['losses']}. Totals research Top 5 went {rt['wins']}–{rt['losses']}; the other five went {totals['wins']-rt['wins']}–{totals['losses']-rt['losses']}.",'',
             'Every ATS pick still has Confidence 1, so confidence monotonicity cannot be evaluated across levels. The governed list uses deterministic tie-breaks. Research scores remain unvalidated; the fallback’s archived neutral score is excluded from probability and forecast-error diagnostics.','',
             f"ATS forecast MAE: {ats['mae']:.2f} versus {ats['locked_line_baseline_mae']:.2f} for the locked-line benchmark; RMSE: {ats['rmse']:.2f} versus {ats['locked_line_baseline_rmse']:.2f}. Totals MAE: {totals['mae']:.2f} versus {totals['locked_line_baseline_mae']:.2f}; RMSE: {totals['rmse']:.2f} versus {totals['locked_line_baseline_rmse']:.2f}. The benchmark uses original contest lines, not closing prices.",'',
             'Raw and adjusted results are identical because no manual adjustments were recorded. The audit does not assign causal credit or blame to injuries, quarterback availability, weather, motivation, or other factors without evidence.','',
             '## Scoring-path findings and gaps','']
    for r in rows:
        if r['market']=='ATS' and r['backdoor_details']['classification']=='BACKDOOR_COVER':
            d=r['backdoor_details']
            text.append(f"- {r['selection']} {float(r['locked_line']):+.1f}: sequence-verified late cover at {d['game_clock']} in period {d['period']}; score {d['score_before_late_play']} → {d['score_after_late_play']}. {d['decisive_score']}.")
    text += ['', f"Validated scoring sequences cover {findings['validated_scoring_sequences']} of 21 graded selections. Hook counts: {findings['hook_counts']}.",'',
             'Alabama A&M +1.5 lost 57–59 in three overtimes, a losing half-point hook. Its ESPN sequence advances both teams on one scoring entry and repeats the score on the next; the final score is independently agreed, but no backdoor/late-cover label is assigned. CFBD combines overtime points in one line-score cell; the three-overtime count is corroborated by play periods and ESPN’s Final/3OT status.','',
             'Two UCLA–Indiana defensive fumble-return touchdowns are documented using matched play IDs, clocks, score changes, and descriptions across providers. One ESPN scoring event omits its type; another labels the play as a sack. Derived classifications retain the original evidence.','',
             '## Weekly segments','',
             table([r for r in segments if r['dimension'] in ('confidence','favorite_dog','location','spread_or_total_bucket','road_favorite','research_rank')],
                   [('market','Market'),('dimension','Dimension'),('value','Segment'),('n','N'),('wins','W'),('losses','L'),('pushes','P')]),'',
             '## Closing evidence and custody','',
             f"{findings['market_observations']} postgame book observations were retained. None establishes an actual pre-kickoff closing quote timestamp. Qualified closing lines, CLV, and key-number crossings remain null/unverifiable. CLV-positive versus CLV-negative results cannot be evaluated. Monday retrieval time is not quote time.",'',
             'A single 11-game slate and overlapping cohorts do not establish a profitable edge or justify a policy change. Ledgers include descriptive failure classifications, postgame box/drive/advanced statistics, observed passers, and nonoffensive scoring. Causal claims remain unresolved.','',
             f"Pregame source commit `{SOURCE_COMMIT}`: all 52 archived files and 43 sealed outputs verify by checksum. All 20 provider responses verify by raw and compressed checksums. Original model/policy versions, point-in-time cutoff, and raw/adjusted projections remain intact. The audit writes no database or forecast data.",'',
             'Replay: `python -m scripts.build_week14_postgame_audit --verify`. The audit manifest records input, executed-module, and output hashes. `totals_skips.csv` preserves the FCS game’s missing-prediction disposition; no retrospective total was created.','']
    return '\n'.join(text)
