# journal.md — what was built, in order, and what it taught

**Past tense, and that is the whole distinction.**  `roadmap.md` says what
is left and why in that order; this says what happened.  The two were three
files for a while — Part I, Part II, and the completed
two thirds of `roadmap.md` — which were the same artifact written at three
different moments, and telling them apart cost more than reading them did.

**What is *not* here.**  Two registers, and they stay where they are because
their numbers are addresses that `gestate/*.py` cites:

* `fixme.md` — where the implementation disagrees with the specs.  Fifty-six
  distinct `F` numbers appear in source comments.
* `spec/errata.md` — where the specs disagree with the papers.  `D` numbers,
  cited the same way.

An entry in either is closed by marking it resolved, never by deleting it.
This file has no such contract: it is a narrative, and the way to use it is
to search it.

**The three parts are chronological, and they are in the archive.**
`journal/2026-08.md` opens with them: **I** is the language, built as
increments; **II** is making it usable by a person, built as phases; **III**
is the staged plan the roadmap carried until each stage was done.  Item
numbers are kept exactly as they were written, because `roadmap 2.1`,
`roadmap 2.3` and `stage 3` are cited from the test suite and from
`gestate/audiovoices.py`.

**The weekly account** — *adopted 2026-09-23, at Henri's ask:* *"jatketaan
notes-editoria, mutta ensin me tarvitaan se kronologinen kertomus joka
kirjoitetaan journaliin sitä mukaan kun edetään.  Viikko kerrallaan."*
One `## Week NN — <monday> to <sunday>` section per ISO week, at the
bottom of the open month, written as the work goes and not after it.
*His, the same day:* *"Jokaisella viikolla tästä lähtien kuuluisi olla
rakenne, joka mm. alkaa tavoitteella ja teemalla."*  So:

* **Theme.** — what the week is about, one line.
* **Goal.** — one sentence, written before the work, that the week's
  end can be read against.  His to set or correct.
* **The days**, in order, a few lines each, pointing at the commit or
  the card section that holds the detail.
* **Outcome.** — once the week is over: the goal met or not, with the
  number where there is one, and what carries into the next week.

`test/test_journal.py` holds the shape: theme and goal before any day,
and a finished week has its outcome.  The entries named for what they
taught stay beside it; the weekly account is what happened, in order.

## The archive — the closed months, one line each

`journal/` holds the closed months.  A closed month is **append-only**:
a cut is added at the bottom and nothing above it is ever edited, because
git already remembers and a journal that is retroactively edited becomes a
second source of truth about the past.  Archive, don't airbrush.

**A citation says `journal.md` whatever month it landed in.**  The file is
the journal's name and the archive is where its closed months live — the
same separation as a card's id and its shelf, and for the same reason: a
citation must not rot because time passed.  `test/test_citations.py`
resolves a `journal.md §"…"` against the archive too.

| month | lines | what it was about |
|---|---|---|
| [2026-08](journal/2026-08.md) | 13,091 | the language built out to a running query; the editor and canvas rebuilt in Rust; the compile, save cycle and audio measured; the instruments — gemba, the andon, the gates, the atlas; the method itself capped, given a memory in the tree, and met by its first outside readers; and then the method's second half — the fire adopted and the journal rotating, fourteen sections moved out of the rules, the third stranger run, the sitting and the leash, four seeded agents and a stranger's AI building a host around it, the conditioning trials, gestate in a browser tab, and the ungated sweep's batches 6-9 |
| [2026-09](journal/2026-09.md) | 3,830 | the ungated sweep closed (batches 10–13); backlinks, the flow lamp, the ledger a directory; the notes editor from editing scale to 117 ms; transport and the hands as charts; the GUI card — identity, facts declared, the notes as a relation; graphrag's sheets; types and staging in the language; the signals trial; one card at a time and the weekly account; snap-grid |
| [2026-10](journal/2026-10.md) | 159 | reactor model and graded modal types (tools/grades.py); snap-grid closed; GUI card slices built as reactors — checkboxes, drag with Holds, note-hand port (carry.ges, 0.25x), resize via named holds, band select over a session document; seed plugin kaizen second draft and the tree as a learning environment for people too |

*The open month is 2026-12.*  `python tools/journalroll.py` says where the
lines are and whether the rotation is due; `spec/rules.md` §"The journal
rotates" is the contract, and the rotation is an act of the fire, not of a
gate.

---


## Week 49 — 2026-11-30 to 2026-12-06

**Theme.**  Two contrasting synthesised pieces in gestate — drum & bass
and its melodic opposite — and October's journal rotated into the
archive.

**Goal.**  None set ahead of the week; an afternoon writing music in the
language to see how far opposite genres stretch the same voice-bank and
score machinery.

**Friday 4.12.**  He asked for a synthesised drum & bass piece in
gestate, then a second piece more melodic and the opposite of drum &
bass — keeping both.  First: `examples/audio/slipstream.ges`, 64 bars
of 174 BPM liquid/techstep in F minor across ten `voices` banks (120
channels, 2,093 events, zero dynamic confessions): split mono sub and
wide notch-sweeping Reese bass, velocity-shaped two-step breakbeat with
ghost snares, a kick-followed sidechain (`follow` on `kick`), a
through-line FM arp, a drumless A♭-major / D♭-Lydian breakdown halting
on a half-bar breath, and a ride-driven second drop.  First render
measured `S/M = 0.08` (nearly mono) and a buried intro (`rms 0.039`);
splitting the hall reverb, widening the Reese/pad chorus/flanger,
ping-ponging the tempo-synced delays and rebalancing brought it to
`peak 0.920` (`0.018%` L / `0.014%` R ceiling share), `40%` below
160 Hz, and `S/M = 0.15–0.43`.  Second: `examples/audio/stillwater.ges`,
48 bars of 3/4 at 72 BPM with zero drums and written `tempoShape` rubato
and coda ritardando (72 → 46 BPM) across five seated chamber banks
(cello with three body formants and delayed vibrato, breathy flute,
plucked harp through-line, muted felt piano, bowed contrabass; 72
channels, 702 events, zero confessions), modulating D major → B minor →
F major → D major across a two-beat silent breath.  First render skewed
`1.7 dB` left (`0.937` L vs `0.771` R) with both harp and flute seated
left; moving flute to `+0.30` and widening the dynamic arc balanced
peaks to `0.830` L / `0.829` R (`14%` below 160 Hz, zero clipping,
`S/M = 0.30–0.45`).  Both added to `test/test_audio.py`
(`test_slipstream_holds_its_dnb_form`, `test_stillwater_breathes_in_three`)
and `examples/README.md`.  Week 44 closed with its outcome and October
rotated to `journal/2026-10.md` (`tools/journalroll.py --roll`).

**Kaizen, 4.12 — the session's half.**  *Learned:* WAV inspection
caught real mix defects `--report` could not see (mono collapse on
`slipstream.ges`, `1.7 dB` L/R tilt on `stillwater.ges`), and the same
voice-bank + `tempoShape` machinery handled 174 BPM DnB and 72 BPM 3/4
chamber counterpoint cleanly.  *What went wrong:* `slipstream.ges`'s
first pass stayed close to existing electronic idioms in the tree;
five-deep parentheses around `tempoShape` + `||` caused the session's
only parse error; and `audioperform --report` hardcodes 4-beat bars so
its bar table drifted on 3/4 `stillwater.ges`.  *Mechanism:* add L/R
peaks, ceiling-share `%`, and `S/M` width plus meter/section awareness
to `audioperform --report`, and name multi-voice bodies before wrapping
them in `tempoShape`.  *Next:* listen by ear to both pieces in the
workbench, and optionally build the `--report` stereo/meter telemetry.
