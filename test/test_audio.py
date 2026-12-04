"""The audio backend — `fixme.md` F87.

`render(source, seconds, rate)` is the whole thing as far as correctness
goes: it steps the signal once per sample and hands back the numbers.  No
file, no audio device, and — like `midi.perform` and `gui.scenes` — nothing
outside gestate, so this file runs anywhere.

Sizes here are small on purpose.  A second of sound is several seconds of
work, and that is the point of the design rather than a defect: this renders
*offline*, and the tests only have to establish that a synth means what it
says.
"""

from __future__ import annotations

import struct
import wave
from pathlib import Path

import pytest

from gestate.audio import (AudioError, golden_text, parse_golden, render,
                           render_frames, write)

ROOT = Path(__file__).resolve().parents[1]
AUDIO_DIR = Path(__file__).resolve().parent.parent / "examples" / "audio"
EXAMPLE = AUDIO_DIR / "blip.ges"
DRUMS = AUDIO_DIR / "drums.ges"

#: Every synth in `examples/audio/`.
EXAMPLES = ["sine.ges", "blip.ges", "drums.ges", "knob.ges", "fm.ges",
            "pluck.ges", "twoknobs.ges", "duet.ges", "stereo.ges",
            "polysine.ges", "fmpoly.ges", "polysaw.ges", "stereopad.ges",
            "quartet.ges", "substrate.ges", "pachelbel.ges", "bell.ges",
            "bar.ges", "membrane.ges",
            # **Three pieces rather than three synths**, and the only
            # entries here with a `sound` and no golden.  They are minutes
            # long, and a golden is re-rendered through the *interpreter*
            # twice per run — the modal examples cost the suite forty-five
            # minutes at two seconds each before they were cut to half a
            # second, and these are three minutes each.
            #
            # Nothing is lost by it.  What they exercise — `string`,
            # `loop`, `damped`, `reverb`, `chorus`, `brickwall` — is
            # covered sample-for-sample against the oracle in
            # `test_delayline.py` and `test_synthlib.py`, where a failure
            # names the combinator rather than the tune; and
            # `test_examples.py` compiles all three every run.  A golden of
            # a composition would be a slow, brittle oracle for things
            # already tested precisely.
            "strings.ges", "strings2.ges", "lead.ges",
            # Three more pieces, for the same reason — and the two `slide`
            # showcases would be the *worst* goldens in the file: the
            # slide oracle walks its whole ring per sample, so a minute of
            # it through the interpreter is the forty-five-minute mistake
            # again.  `test_delayline.py` checks the node itself
            # sample-for-sample against all three engines.
            "gyre.ges", "bottleneck.ges", "flutter.ges",
            # A canvas rather than a synth, so no golden for the reason
            # `substrate.ges` has none: what it *shows* is the point, and a
            # buffer of the sound it makes would not check that.
            "spectrum.ges", "envelope.ges",
            # Written to find out what a notation format has to carry
            # (`doc/notes/notes-on-writing-a-piece.md`), so it is a piece
            # and has no golden for the reason the others have none —
            # and the thing it is evidence *for* is a log, not a buffer.
            "arc.ges",
            # `arc.ges` again, with its notes in a `.notes` file
            # (`spec/drawnscores.md`).  The two stand side by side on
            # purpose: `arc.ges` is the exhibit that log was written from,
            # so it is kept exactly as it was, and parity between them is
            # a real A/B a person can render and hear.  No golden, for
            # `arc.ges`'s reason — and `test_drawnscores.py` holds the
            # pair to the same 219 notes, which is a stronger oracle than
            # a buffer.
            "arcnotes.ges",
            # The loose-brief locrian — *"anything that sounds like
            # locrian"* — and a piece for the same reason `arc.ges` is
            # one.  No golden: what it is evidence for is whether a mode
            # lands on an ear, which no buffer decides.  What *is*
            # checkable about it is checked by `tools/modecheck.py`,
            # whose counts its own header quotes.
            "hollow.ges",
            # `spec/annotations.md`'s demo: one line, two voices, one of
            # which reads the mark.  No golden — what it shows is that
            # the *ignoring* voice is bit-identical under the mark, and a
            # buffer of one rendering cannot say that.
            # `test_annotations.py` renders both and compares.
            "marked.ges",
            # The gallery's readout, and the same reasoning twice over:
            # what it *shows* is the point, and it is an endless seeded
            # piece besides, so a golden is impossible by construction.
            # What it draws is held to `gestate/gui.py` in a real browser
            # and under `wasmtime` (`test_online.py`, `test_gallery.py`),
            # which is a sharper oracle than a buffer of its sound.
            "mirror.ges",
            # A soundscape: no score, no notes, no keyboard — every input
            # moved by an `Envelope` read against `elapsed`.  No golden for
            # the reason the pieces have none: ninety seconds re-rendered
            # through the interpreter twice a run, for a thing whose
            # combinators are already checked sample-for-sample elsewhere.
            "scenery.ges",
            # A joke with a `slide` in it — the dubgate with a portamento
            # violin over the top.  A piece, so no golden, same as the
            # others; what it exercises (`gateOn`, `slew`, `slide`, the
            # signal-resonance filters) is each tested by name elsewhere,
            # and `test_examples.py` compiles it every run.
            "violin.ges",
            # The Float-knob showcase for the CLAP export — a drone whose
            # two dials are the interface.  A drone, so no golden; the
            # knobs themselves are exercised by `test_export.py`.
            "warmdrone.ges",
            # The tempo showcase: a drum machine whose every envelope is
            # arithmetic on `beat`, so the DAW's transport conducts it.
            # A groove, so no golden; the host clock is exercised by
            # `test_export.py`'s beat parity.
            "fourfloor.ges",
            # The stereo showcase: a pluck alternating ears on the beat,
            # a detuned bed, a crossing swoosh.  A piece, so no golden;
            # the two-channel port is exercised by `test_export.py`'s
            # stereo parity.
            "pingpong.ges",
            # Two endless, seeded pieces (`cycle` + `sown`), so they are
            # the dynamic path's to play and a golden is impossible by
            # construction — a bake would refuse them by name
            # (`unfolding_names`).  What they exercise is pinned in
            # `test_sownscore.py` and `test_lazyscore.py`, and the
            # rejoin-cost measurement carries a fixture of `moods.ges`'s
            # own shape.
            "moods.ges", "nightdrive.ges",
            # The two listeners: hold keys on one bank, the line comes
            # out another — chancy and deterministic respectively.  A
            # probe piece with no hands is honest silence, so a golden
            # would be a buffer of nothing; the listening semantics are
            # pinned in `test_probescore.py`, keyboard to line, end to
            # end.
            "arpeggiator.ges", "ladder.ges",
            # The trio that waits: a listening piece is honest silence
            # without hands, so a golden would be a buffer of nothing.
            # `test_probescore.py` holds its `FromMIDI` instance, and
            # the listening semantics are pinned there end to end.
            "jazz.ges",
            # **All three halves at once** — an unfolding seeded score, a
            # compiled synth, and a canvas.  No golden for both of the
            # reasons above at the same time: the score is `cycle` +
            # `draw`, so a bake refuses it by name, and what the canvas
            # *shows* is the point, which a buffer of the sound would not
            # check.  The picture is pinned instead where a picture can
            # be — `shell/panel/tests/substrate_parity.rs` walks this
            # file's own `substrate` and compares it with what `gui.py`
            # draws, captions included.
            "lantern.ges",
            # One figure and a number saying how finely to divide it: an
            # `unfold` writes each turn from the last, so the score is
            # endless and a bake refuses it by name (`unfolding_names`)
            # exactly as the seeded pieces are refused — deterministic
            # here, which changes nothing about the golden.  What it
            # exercises is `unfold` under `>>=` into two banks at once,
            # pinned in `test_lazyscore.py`, and `test_examples.py`
            # compiles it every run.
            "spiral.ges",
            # `spec/scope.md`'s two demos.  `scoped.ges` is a canvas —
            # the trace *drawn* is the point, and a buffer of the wobbling
            # sine under it would not check the drawing; `compressor.ges`
            # is the margin's — `in` swells where `out` dips, beside the
            # lines that made them, which no buffer of `out` alone shows.
            # The tap itself is pinned where a tap can be:
            # `test_audiollvm.py` checks a scope is identity on the sound
            # and publishes the ring it saw, and `test_audioeditor.py`
            # runs `scoped.ges`'s own file from playing engine to trace
            # points.
            "scoped.ges", "compressor.ges",
            # A scored piece wearing its instrument's face: the prelude's
            # ladder through an eight-voice bank, with a probe canvas —
            # the disc and the hammer lamps — over it.  Scored, so no
            # golden for the roster's standing reason (a schedule with no
            # hands is silent voices), and the canvas is the substrate
            # reason at once.  `test_session.py` replays the session that
            # wrote it (`chopin-session.ges`), canvas asks included.
            "chopin.ges",
            # An endless chancy piece — `cycle` + `draw` in the `do`
            # notation — so a bake refuses it by name (`unfolding_names`)
            # exactly as the sown pieces above are refused.  Roll the
            # seed and the chimes tell a different night, which is the
            # piece's point and a golden's disproof.
            "undertow.ges",
            # The score box's demo (`spec/scorebox.md`): three `notes`
            # asks over two hands, one written and one drawn.  No
            # golden for both of the standing reasons at once — the
            # right hand is a `draw`, so a buffer would pin one take
            # of a piece whose point is that it has many, and what the
            # boxes *show* is the example, which no buffer checks.
            # `test_scorebox.py` builds all three of its rolls.
            "noted.ges",
            # The same box on a whole arrangement rather than four
            # bars: a minute exactly, four parts entering and leaving,
            # so what the roll shows is *shape*.  No golden for
            # `noted.ges`'s reasons — a `draw` in the middle eight, and
            # a picture is what it is for — and `test_scorebox.py`
            # holds the form its header claims.
            "minute.ges",
            # Three parts on three different grids at once — triplets
            # over whole bars under a dotted tune — which is the
            # polyphony argument `pachelbel.ges` makes note against
            # note, made where the parts *disagree* about the beat.
            # Scored, so no golden for the roster's standing reason
            # below; the disagreement itself is arithmetic in the score
            # algebra, and `test_music.py` holds `|/` and `|*` to it.
            "moon_sonata.ges",
            # The `using`/`given` showcase — a knob threaded implicitly
            # through three levels of a drone (`doc/unused.md`).  No
            # golden, and the reason is that a buffer would be the wrong
            # oracle for it: what this file exists to prove is that an
            # implicit *is* an ordinary extra argument, and the way to
            # prove that is to render the same program with the argument
            # written out and compare the two sample for sample.  That is
            # `test_implicits.py`'s
            # `test_an_implicit_renders_the_same_as_the_parameter_it_hides`,
            # which pins the claim rather than one buffer of it.
            "tuning.ges",
            # Seven phrases losing a little more of themselves each pass.
            # No golden, and for a better reason than the roster's usual
            # one: what this file claims is a *shape* — that the week
            # thins and ends in silence — and a golden would pin the
            # samples while saying nothing about the claim.  The shape is
            # asserted directly instead, in
            # `test_the_week_thins_until_it_is_silence` below, which is
            # the assertion the file's own header prints.
            "week.ges",
            # A written twelve-bar blues, and the first file here that is
            # a *score* and a `beat`-driven kit at once — the band plays
            # notes, the drummer plays time.  No golden for the roster's
            # standing scored reason, and its own claims are asserted
            # directly instead, the way `week.ges`'s are just above: the
            # form is one phrase written once and played twice, and the
            # shuffle is arithmetic.  See
            # `test_the_blues_writes_its_phrase_once` below.
            "blues.ges",
            # A first song, written in the room for a friend who asked
            # how he would write his own: the intermediate lesson-1
            # instrument untouched, and a nursery tune as three named
            # lines.  Scored, so no golden for the roster's standing
            # reason (a schedule with no hands is silent voices); the
            # instrument is `examples/intermediate/01-instrument.ges`
            # verbatim and `test_courses.py` builds that, and
            # `test_examples.py` compiles this one every run.
            "twinkle.ges",
            # Two pieces written in the room on 2026-08-28 for Timo, who
            # spent the evening asking and then asked for music.  Both
            # scored, so no golden for the roster's standing reason; what
            # each claims about itself is asserted directly below, the
            # way `blues.ges`'s claims are.  A Friday blues whose second
            # chorus is the first one an octave down and softer, and
            # whose third opens in stop-time —
            # `test_the_friday_blues_goes_quiet_then_stops`.
            "perjantai.ges",
            # An instrumental in the shape of a lyric: a refrain in 7/8,
            # a 7/4 riff whose lowest note lands on beat five, a humppa
            # on Timo's beat, and a silence where the friends were —
            # `test_tiksi_counts_its_sevens`.
            "tiksi.ges",
            # The first piece made together — Henri's phrases, the
            # session's band, the deal in its header.  A piece, so no
            # golden for the roster's standing reason; the form it
            # claims — the stop, the calm, the trill turned ornament,
            # the picardy landing — is what
            # `test_together_stops_calms_and_lands_major` asserts.
            "together.ges",
            # A blues in E in ABA rather than in choruses of one form,
            # written to a brief: away to the subdominant and back, a
            # deceptive cadence ending the middle, a perfect one ending
            # the piece, and the last chorus in stop-time.  A piece, so
            # no golden for the roster's standing reason; the three
            # cadences and the holes are what
            # `test_the_crossroads_lands_three_different_ways` asserts.
            "crossroads.ges",
            # A 64-bar 174 BPM liquid/techstep drum & bass piece in F minor
            # with split sub + notch-sweeping Reese bass, an Ab-major /
            # Db-lydian breakdown, a through-line FM arp, and a ride-driven
            # second drop.  Scored, so no golden for the roster's standing
            # reason; `test_slipstream_holds_its_dnb_form` asserts its shape.
            "slipstream.ges",
            # A slow 48-bar 3/4 pastoral waltz at 72 BPM with written
            # `tempoShape` rubato and zero percussion — cello, flute, harp,
            # felt piano, and contrabass modulating D major -> B minor ->
            # F major -> D major.  Scored, so no golden for the roster's
            # standing reason; `test_stillwater_breathes_in_three` asserts it.
            "stillwater.ges"]

#: The ones with committed golden buffers — all of them, now.  `knob.ges`
#: had none for as long as the interpreter and the engine disagreed about
#: what a control tick *is* (`spec/liveaudio.md` open question 3): a golden
#: would have frozen one of the two answers.  An instant is a set of
#: arrivals since, a block boundary is one instant on both clocks, and the
#: two agree — so the control-rate example has an oracle like the others,
#: and its header carries the block schedule it was rendered at.
#: The **scored** examples have none, and for a reason rather than an
#: omission: what they play is decided by a *schedule* and a keyboard, so a
#: golden of one with neither would be a golden of silent voices.
#: `test_audionotes.py` renders `duet.ges` bit-identically against the
#: oracle *with* a schedule, which is the same check with the notes
#: supplied; `test_synthlib.py` checks the other four the same way.
GOLDEN = ["sine.ges", "blip.ges", "drums.ges", "knob.ges", "fm.ges",
          "pluck.ges", "twoknobs.ges", "stereo.ges",
          # The three modal examples.  Rendered at 6 kHz rather than the
          # 1-2 kHz the older ones use, because a bell's top partial is at
          # 1965 Hz and a golden below its Nyquist would be an oracle for
          # aliasing rather than for the bell.
          #
          # **Half a second, not two.**  Made at two seconds first — 12,000
          # samples against the 600-1,200 every other golden holds — and
          # each is re-rendered twice by the tests below, through the
          # *interpreter*.  That one decision took the suite from fourteen
          # minutes to over an hour.  A golden is an oracle, not a
          # recording: it has to be long enough to contain the sound and no
          # longer.
          "bell.ges", "bar.ges", "membrane.ges"]

#: Low and short: enough samples to see shape, few enough to be quick.
RATE = 4000
SECONDS = 0.12


def _source() -> str:
    return EXAMPLE.read_text()


# ── The example ─────────────────────────────────────────────────────────────


def test_it_renders_the_right_number_of_samples():
    assert len(render(_source(), SECONDS, RATE)) == int(SECONDS * RATE)


def test_the_samples_are_in_range():
    samples = render(_source(), SECONDS, RATE)
    assert all(-1.0 <= s <= 1.0 for s in samples)
    assert max(abs(s) for s in samples) > 0.05, "silent"


def test_it_is_not_a_constant():
    """An oscillator that never moved would still be "in range"."""
    samples = render(_source(), SECONDS, RATE)
    assert len(set(round(s, 4) for s in samples)) > 20


def test_the_envelope_decays_across_a_note():
    """Loud at the attack, quiet by the end — the cubic decay.

    Measured as peak amplitude in the first and last quarter of one note,
    which is what an envelope *is* independent of the waveform under it.
    """
    rate, speed = 4000, 4
    per_note = rate // speed
    samples = render(_source(), per_note / rate, rate)
    quarter = per_note // 4
    early = max(abs(s) for s in samples[:quarter])
    late = max(abs(s) for s in samples[-quarter:])
    assert late < early / 2, f"attack {early:.3f}, tail {late:.3f}"


def test_the_phase_is_continuous_across_a_note_change():
    """`blip.ges` has no large single-sample step anywhere.  **A smoke
    check, and not the phase property it used to claim.**

    It was written as the gate for `fixme.md` F88's *"the phase is
    accumulated rather than computed from the sample number"*, and it does
    not hold it.  Measured 2026-08-25 by putting the defect back —
    `stepVoice` computing `wrap (toFloat n * noteAt n / sampleRate)` — and
    this test passed: 0.2226 either way, because the largest neighbouring
    step in this program is the **sawtooth's own wrap** and not the seam.
    And it could not have been otherwise: `envAt` is a cubed decay, so the
    level just before a note boundary is 0.0000 and the phase change
    happens where there is nothing to hear.  The example cannot exhibit
    the defect, so no threshold over it can gate the property.

    What holds the property is the test below, on a fixture that can show
    it.  What this one still holds is worth keeping: whatever the example
    is changed to, it does not click.
    """
    rate = 4000
    samples = render(_source(), 0.3, rate)         # spans a note boundary
    jumps = [abs(samples[i + 1] - samples[i]) for i in range(len(samples) - 1)]
    assert max(jumps) < 0.5, f"largest step {max(jumps):.3f}"


#: A sine that changes frequency once, at a level that does not fade — the
#: fixture `blip.ges` cannot be.  Three choices in it are load-bearing and
#: each was measured:
#:
#: * **`sineOf`, not `sawOf`.**  A saw steps a whole amplitude at every
#:   wrap, which swamps the seam; a sine's largest honest step is
#:   `2*pi*f/rate` and anything above that came from somewhere else.
#: * **No envelope.**  A percussive envelope silences the note end, which
#:   is exactly how the seam hid in the example.
#: * **233 Hz to 317 Hz, and the change at `sampleRate/24`.**  The boundary
#:   must not land on a whole number of cycles of *either* frequency.  When
#:   it does the defect is genuinely invisible — the first draft of this
#:   fixture used 100 Hz to 150 Hz at `sampleRate/25`, where `320*100/8000`
#:   and `320*150/8000` are both whole, both phases are 0.0 at the seam,
#:   and the broken program measured 0.1175 against the correct one's
#:   0.1177.  Two primes and an odd boundary are not decoration.
_SUSTAINED = """
half : Int
half = floor (sampleRate / 24.0)

noteAt : Int -> Float
noteAt n = case prim_div_int n half of
    0 -> 233.0
    _ -> 317.0

Phase := Phase Float

stepPhase : Phase -> Int -> Phase
stepPhase v n = case v of
    Phase p -> Phase (wrap (p + noteAt n / sampleRate))

heard : Phase -> Float
heard v = case v of
    Phase p -> sineOf p

sound : Sig Float
sound = map heard (scan stepPhase (Phase 0.0) ticks)
"""


def test_the_phase_carries_across_a_frequency_change():
    """**Accumulated, not computed from `n` — `fixme.md` F88, gated.**

    `wrap (p + f/rate)` carries the phase over a frequency change;
    `wrap (n*f/rate)` restarts it wherever the new frequency happens to
    put it, and the seam is a step of up to two amplitudes in one sample.

    The oracle is the sine's own arithmetic rather than a number somebody
    picked: neighbouring samples of a sine at `f` cannot differ by more
    than `2*pi*f/rate`, so anything half again as large is a discontinuity
    and nothing else.  **Measured 2026-08-25**, with the step function
    changed to `wrap (toFloat n * noteAt n / sampleRate)`: 1.8159 against
    this test's ceiling of 0.3735, and 0.8926 at the least favourable
    boundary tried.  Correct, it measures 0.2483 — which is the ceiling's
    own `2*pi*317/8000`, to four figures, and that agreement is the
    evidence that the bound is the right one.

    **What this does not hold**, said out loud because the entry it gates
    is `partial` for exactly this reason: it pins the *technique*, not
    `examples/audio/blip.ges`.  The example could be changed to compute
    its phase from `n` and this test would stay green.
    """
    import math

    rate = 8000
    samples = render(_SUSTAINED, 0.08, rate)       # spans the frequency change
    jumps = [abs(samples[i + 1] - samples[i]) for i in range(len(samples) - 1)]
    ceiling = 1.5 * 2.0 * math.pi * 317.0 / rate
    assert max(jumps) < ceiling, (
        f"largest step {max(jumps):.4f}, ceiling {ceiling:.4f} — a sine at "
        f"317 Hz cannot step that far in one sample, so the phase restarted "
        f"at the frequency change instead of carrying")


def test_the_filter_smooths_it():
    """`lowpass` is a signal transformation, so it must change the signal.

    Compared against the same program with the filter opened right up.
    """
    filtered = render(_source(), SECONDS, RATE)
    opened = render(_source().replace("lowpass 0.25 raw", "lowpass 1.0 raw"),
                    SECONDS, RATE)
    rough = lambda xs: sum(abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1))
    assert rough(filtered) < rough(opened)


# ── The backend ─────────────────────────────────────────────────────────────


def test_zero_seconds_renders_nothing():
    assert render(_source(), 0.0, RATE) == []


def test_the_sample_rate_is_the_renderers_business():
    """The same program at two rates: more samples, same length of sound."""
    a = render(_source(), SECONDS, 4000)
    b = render(_source(), SECONDS, 8000)
    assert len(b) == 2 * len(a)


def test_a_synth_that_never_reads_ticks_is_rejected():
    """It has no clock, so it cannot advance — say so rather than hang."""
    with pytest.raises(AudioError, match="no clock|never reads"):
        render("sound : Sig Float\nsound = 0.0 ::: never\n", SECONDS, RATE)


def test_a_sound_that_is_not_a_signal_is_rejected():
    from gestate.unify import UnifyError

    with pytest.raises((AudioError, UnifyError)):
        render("sound : Float\nsound = 0.5\n", SECONDS, RATE)


def test_write_produces_a_playable_wav(tmp_path):
    path = tmp_path / "out.wav"
    n, peak = write(_source(), str(path), SECONDS, RATE)
    with wave.open(str(path)) as f:
        assert f.getnchannels() == 1
        assert f.getsampwidth() == 2
        assert f.getframerate() == RATE
        assert f.getnframes() == n
        frames = f.readframes(n)
    values = struct.unpack(f"<{n}h", frames)
    assert max(abs(v) for v in values) == pytest.approx(peak * 32767, rel=0.01)


#: A frame type and two constants — the smallest program that is not mono.
STEREO = ("Stereo := Stereo Float Float\n"
          "\nframeOf : Float -> Float -> Stereo\nframeOf l r = Stereo l r\n"
          "\nsound : Sig Stereo\n"
          "sound = zip frameOf (map (n => 0.25) ticks)"
          " (map (n => negate 0.5) ticks)\n")


def test_a_record_of_floats_renders_one_frame_per_instant():
    """The channel count is the program's, read off the value."""
    frames = render_frames(STEREO, SECONDS, RATE)
    assert len(frames) == int(SECONDS * RATE)
    assert set(frames) == {(0.25, -0.5)}


def test_render_refuses_a_multichannel_sound_by_name():
    """`render` is the mono view, and says so rather than losing a channel."""
    with pytest.raises(AudioError, match="2 channels.*render_frames"):
        render(STEREO, SECONDS, RATE)


def test_a_mono_program_still_renders_one_float_per_instant():
    """`render_frames` did not change what `render` means."""
    assert render_frames(_source(), SECONDS, RATE) == [
        (s,) for s in render(_source(), SECONDS, RATE)]


def test_write_produces_a_stereo_wav(tmp_path):
    """Two channels, interleaved left then right — field order, as written."""
    path = tmp_path / "out.wav"
    n, peak = write(STEREO, str(path), SECONDS, RATE)
    with wave.open(str(path)) as f:
        assert f.getnchannels() == 2
        assert f.getnframes() == n == int(SECONDS * RATE)
        values = struct.unpack(f"<{2 * n}h", f.readframes(n))
    assert values[0::2] == tuple([int(0.25 * 32767)] * n)
    assert values[1::2] == tuple([int(-0.5 * 32767)] * n)
    assert peak == 0.5


def test_a_frame_whose_fields_are_not_numbers_is_rejected():
    """A record of `Float`s and nothing else — say which field, and why."""
    bad = ("Mixed := Mixed Float Int\n"
           "\nframeOf : Float -> Int -> Mixed\nframeOf a b = Mixed a b\n"
           "\nsound : Sig Mixed\n"
           "sound = zip frameOf (map (n => 0.25) ticks) ticks\n")
    with pytest.raises(AudioError, match="field 1"):
        render_frames(bad, SECONDS, RATE)


def test_samples_are_clamped_not_normalised(tmp_path):
    """A synth that goes over 1.0 should sound like it did."""
    loud = "sound : Sig Float\nsound = gain 4.0 (map (n => 1.0) ticks)\n"
    path = tmp_path / "loud.wav"
    write(loud, str(path), SECONDS, RATE)
    with wave.open(str(path)) as f:
        values = struct.unpack(f"<{f.getnframes()}h", f.readframes(f.getnframes()))
    assert max(values) == 32767


# ── The building blocks in `audio.ges` ──────────────────────────────────────


def _first(src: str) -> float:
    return render(src, 4 / RATE, RATE)[3]


def test_the_oscillator_shapes():
    from gestate.pipeline import evaluate

    def at(fn, p):
        return evaluate(f"main : Float\nmain = {fn} {p}\n")

    # Read them out of the prelude files directly, with a stub `sampleRate`.
    # `signal.ges` too: `audio.ges`'s `lowpass` is built on its `scan`.
    root = Path(__file__).resolve().parent.parent / "gestate"
    src = ((root / "signal.ges").read_text() + "\n"
           + (root / "audio.ges").read_text())
    prog = src + "\nsampleRate : Float\nsampleRate = 100.0\n"
    for expr, want in [("sawOf 0.0", "-1.0"), ("sawOf 1.0", "1.0"),
                       ("squareOf 0.25", "1.0"), ("squareOf 0.75", "-1.0"),
                       ("triangleOf 0.5", "1.0"), ("triangleOf 0.0", "-1.0"),
                       ("wrap 2.75", "0.75"), ("clip 3.0", "1.0"),
                       ("seconds 1.0", "100")]:
        got = evaluate(prog + f"\nmain : Float\nmain = {expr}\n"
                       if want.endswith(".0") or "." in want
                       else prog + f"\nmain : Int\nmain = {expr}\n")
        assert got == want, f"{expr} gave {got}"


# ── `drums.ges` — three voices and a noise source ───────────────────────────


def _not_ignored(paths: list) -> set:
    """The names git would actually carry, of those given.

    **A sketch is not an example.**  `untitled.ges` is gitignored — the
    editor's starter file, which *"is not a piece and never becomes one:
    it is the starter, and the moment it is worth keeping it gets a
    name"* (`.gitignore`, F154) — and since 2026-09-05 so is its
    `untitled.notes`.  Globbing the working tree counted those, so the
    gate went red on the author's own machine the moment he sketched,
    and green on every clone.  **A gate that fires because somebody used
    the editor is a gate that teaches people to stop reading it.**

    Ignored rather than tracked, deliberately: a genuinely new example
    that nobody has committed yet *should* still be caught, which is the
    whole point of this check.  Only what git is told to disregard is
    disregarded here.

    Falls back to the plain list where there is no git — a tarball is a
    real way to read this tree, and the answer there is the same one a
    clone gets.
    """
    import subprocess

    try:
        out = subprocess.run(["git", "check-ignore", "--stdin"],
                             cwd=ROOT, input="\n".join(str(p) for p in paths),
                             capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):        # noqa: BLE001
        return {p.name for p in paths}
    ignored = {line.strip() for line in out.stdout.splitlines() if line.strip()}
    return {p.name for p in paths if str(p) not in ignored}


def test_every_audio_example_is_exercised_here():
    assert _not_ignored(sorted(AUDIO_DIR.glob("*.ges"))) == set(EXAMPLES)


def _steps(rate=3000, bars=1.0):
    """The peak of each sixteenth of a bar."""
    tempo = 96
    per = int(rate * 15 / tempo)
    samples = render(DRUMS.read_text(), 16 * per * bars / rate, rate)
    return [max((abs(x) for x in samples[i * per:(i + 1) * per]), default=0.0)
            for i in range(int(16 * bars))]


def test_the_pattern_is_where_it_says():
    peaks = _steps(bars=0.5)
    loud = [i for i, p in enumerate(peaks) if p > 0.05]
    quiet = [i for i, p in enumerate(peaks) if p < 0.001]
    # Kicks on 0 and 6, snare on 4, hats on the evens — so every even
    # sixteenth sounds and every odd one is silent.
    assert loud == [0, 2, 4, 6], loud
    assert quiet == [1, 3, 5, 7], quiet


def test_the_kick_is_louder_than_the_hat():
    peaks = _steps(bars=0.25)
    assert peaks[0] > peaks[2] * 2, peaks[:3]


def test_the_noise_is_reproducible():
    """It is a fold over a seed, not a random source: same file every time."""
    a = render(DRUMS.read_text(), 0.05, 3000)
    b = render(DRUMS.read_text(), 0.05, 3000)
    assert a == b


def test_the_noise_is_actually_noisy():
    """A snare that repeated every few samples would be a tone."""
    rate, tempo = 3000, 96
    per = int(rate * 15 / tempo)
    samples = render(DRUMS.read_text(), 5 * per / rate, rate)
    snare = samples[4 * per:4 * per + per // 4]
    assert len(set(round(s, 4) for s in snare)) > len(snare) // 2


def test_it_stays_in_range():
    samples = render(DRUMS.read_text(), 0.15, 3000)
    assert all(-1.0 <= s <= 1.0 for s in samples)


# ── The golden buffers — `spec/liveaudio.md` stage 7.0 ──────────────────────
#
# Everything above asserts a *property* of the sound: in range, decaying,
# noisy, on the beat.  Those are what tell you a synth means what it says,
# and none of them pins the numbers.
#
# Stage 7 needs the numbers.  `render()` stops being the product and becomes
# the oracle: graph extraction, block rendering and generated code are each
# verified by rendering the same program both ways and comparing samples, so
# a committed buffer is what those comparisons are against.  Without it
# stages 7.2–7.4 have nothing to be wrong against.


def _golden(name: str) -> tuple[dict[str, str], list[float]]:
    path = (AUDIO_DIR / name).with_suffix(".samples")
    assert path.exists(), (
        f"{path.name} has not been rendered — "
        f"`python -m gestate.audio examples/audio/{name} --golden`")
    return parse_golden(path.read_text())


@pytest.mark.golden
@pytest.mark.parametrize("name", GOLDEN)
def test_the_committed_samples_are_what_renders_today(name):
    """Exact equality, sample for sample.

    Exact rather than approximate on purpose, and it is legitimate here for
    a stated reason: a gestate synth is `+ - * /` on doubles and integer
    arithmetic, all of which are correctly rounded, so the render is
    reproducible bit for bit rather than merely closely.

    **This docstring used to predict that `sin`/`exp` arriving would force
    it into a tolerance argument, and that prediction was half wrong.**
    They have arrived — `fm.ges` and `pluck.ges` are built on them — and
    the comparison is still exact *on one machine*, because the question
    was never accuracy but **identity**: the interpreter's `math.sin` and
    the generated code's `llvm.sin.f64` reach the same libm.
    `test_transcendental.py` measures that rather than assuming it.

    **On another machine it is not a claim anybody can check**, and that
    was found by moving the suite: `pluck.ges`, the only golden built on
    `exp`, differed in 3 samples of 1200 by 2.22e-16 — one place in the
    last — between two machines *reporting the same glibc*.  Same version,
    different dispatch.  So the header carries a `libm_fingerprint`, which
    asks the functions themselves rather than trusting a version string,
    and a golden that differs **and** was made under a different one is
    **skipped** rather than failed.

    The skip is narrow on purpose.  It needs all three of: the samples
    differ, the fingerprint differs, and every difference is within a few
    places in the last — so a real regression on a new machine still fails,
    and a golden from *this* machine is compared exactly as before.

    The settings come out of the file's own header, so re-rendering cannot
    quietly use a different rate than the numbers were made at.
    """
    header, want = _golden(name)
    rate, seconds = int(header["rate"]), float(header["seconds"])
    control = int(header["control_every"]) if "control_every" in header else None
    # `channels` in the header picks the reader: a mono golden is a list of
    # floats and `render` hands back exactly that, a multi-channel one is a
    # list of frames and `render_frames` does.  Comparing either against the
    # wrong one would compare a float with a tuple and fail loudly, which is
    # the failure mode to want here.
    read = render if int(header.get("channels", 1)) == 1 else render_frames
    got = read((AUDIO_DIR / name).read_text(), seconds, rate,
               control_every=control)

    assert len(want) == int(header["samples"]) == int(seconds * rate)
    assert len(got) == len(want)
    if got != want:
        i, (a, b) = next((i, p) for i, p in enumerate(zip(got, want))
                         if p[0] != p[1])
        _skip_if_another_machines_libm(name, header, got, want)
        pytest.fail(
            f"{name} first differs at sample {i} of {len(want)}: "
            f"rendered {a!r}, committed {b!r}.  If that is meant, "
            f"`python -m gestate.audio examples/audio/{name} --golden`")


#: How far apart two renders may be and still be called *the same numbers
#: through a different libm*: four places in the last, relative.  `sin`,
#: `cos`, `exp` and `log` are within an ulp or so in every implementation
#: anyone ships, and a feedback path can carry one a little further; a
#: changed evaluator moves a sample by vastly more than this.
_LIBM_SLACK = 4 * 2.220446049250313e-16


def _skip_if_another_machines_libm(name, header, got, want) -> None:
    """Skip — *yellow*, not green — when the difference is only the machine.

    Three conditions, and all of them are needed.  Without the fingerprint
    check a genuine regression here would be excused anywhere; without the
    magnitude check the fingerprint would excuse any regression made on a
    new machine; and without doing this only *after* the samples differ, a
    golden that still matches would be skipped instead of passing, which
    would quietly stop testing on every machine but one.
    """
    from gestate.audio import libm_fingerprint

    made_under = header.get("libm")
    here = libm_fingerprint()
    if made_under is None or made_under == here:
        return

    def flat(xs):
        return [v for x in xs for v in (x if isinstance(x, tuple) else (x,))]

    worst = max(abs(a - b) / max(abs(b), 1e-9)
                for a, b in zip(flat(got), flat(want)) if a != b)
    if worst > _LIBM_SLACK:
        return
    pytest.skip(
        f"{name}'s golden was made where libm is {made_under} and this is "
        f"{here}; {sum(1 for a, b in zip(flat(got), flat(want)) if a != b)} "
        f"of {len(flat(want))} samples differ by at most {worst:.3g} "
        f"relative, which is the last place or two.  Exactness is a claim "
        f"about one machine.  `python -m gestate.audio "
        f"examples/audio/{name} --golden` makes this the machine of record."
    )


@pytest.mark.golden
@pytest.mark.parametrize("name", GOLDEN)
def test_the_golden_window_is_not_just_silence(name):
    """A golden of the first ten samples would pass every test above.

    Each window was chosen to *contain* the thing its example is about, and
    a shorter one regenerated by accident would lose that quietly.  So the
    window is checked for what it is supposed to hold.
    """
    header, samples = _golden(name)
    rate = int(header["rate"])
    flat = [x for s in samples for x in (s if isinstance(s, tuple) else (s,))]
    assert max(abs(x) for x in flat) > 0.05, "silent"

    if name == "sine.ges":
        # The whole envelope, which is the only thing this example is: it
        # starts before the note, it is loud at `onAt`, and it has fallen
        # to silence a release after `offAt`.  A window that stopped at the
        # sustain would show a tone and pin nothing.
        on, off, release = rate // 10, rate // 2, int(0.4 * rate)
        assert len(samples) > off + release, "the window stops before the end"
        assert max(abs(s) for s in samples[:on - 1]) == 0.0, "sounding early"
        assert max(abs(s) for s in samples[on:off]) > 0.05, "no note"
        assert max(abs(s) for s in samples[off + release:]) == 0.0, \
            "the release does not reach silence"
    elif name == "blip.ges":
        # `speed` is 4 notes a second, so more than a quarter-second of
        # samples means the window crosses a note change — the phase
        # continuity the example exists to demonstrate.
        assert len(samples) > rate // 4, "one note only: no note change"
    elif name == "fm.ges":
        # Three notes a second, so half a second crosses a boundary — and
        # what this example is *about* is the index envelope, which makes
        # the start of a note spectrally unlike its end.
        assert len(samples) > rate // 3, "one note only: no note change"
    elif name == "pluck.ges":
        # Two notes a second.  The decay is the point, so the window has to
        # contain enough of one note to show it falling away.
        assert len(samples) > rate // 2, "the window stops inside one note"
        head = max(abs(s) for s in samples[:rate // 8])
        tail = max(abs(s) for s in samples[rate // 2 - rate // 8:rate // 2])
        assert tail < head / 2, "the note does not decay across the window"
    elif name == "twoknobs.ges":
        # The oracle drives every control channel with the sample index, so
        # both knobs sweep and then clamp at 100.  The window has to hold
        # enough boundaries for that sweep to be audible — a golden taken
        # after both had pinned would be a steady tone, and would pass
        # while testing nothing about having two of them.
        every = int(header["control_every"])
        assert len(samples) > 3 * every, "too short to hold a knob change"
        before = samples[:every]
        after = samples[2 * every:3 * every]
        assert before != after, "the knobs change nothing across a boundary"
    elif name == "knob.ges":
        # What this example is *for* is the control clock, so a window that
        # did not cross a boundary would pin nothing the other two do not.
        every = int(header["control_every"])
        assert len(samples) > 4 * every, "too short to hold a control tick"
        # And the knob has to be doing something: the oracle feeds the
        # sample index as the control value, so the pitch climbs and the
        # second half of the window cannot repeat the first.
        half = len(samples) // 2
        assert samples[:half] != samples[half:2 * half], "the knob does nothing"
    elif name == "stereo.ges":
        # The one example whose golden is frames rather than floats, so the
        # shape is asserted first: a mono render of it would be the failure
        # this file exists to catch, and it would be *in range* and *not a
        # constant* like everything else.
        assert all(isinstance(s, tuple) and len(s) == 2 for s in samples)
        assert samples[0][0] == samples[0][1], "the two do not start in phase"
        # 440 against 442 is two hertz, so the channels are in opposition a
        # quarter of a second in.  A window that stopped before that would
        # show them agreeing to three decimals and pin nothing.
        assert len(samples) > rate // 4, "too short for the channels to part"
        assert max(abs(l - r) for l, r in samples) > 1.0, "the channels agree"
    elif name in ("bell.ges", "bar.ges", "membrane.ges"):
        # **Struck, and then ringing** — which is what modal synthesis is,
        # and what `resonate` gives that `bandpassSvf` could not.  The
        # window has to hold both halves: one that caught only the attack
        # would pin a click, and one that caught only the tail would pin a
        # tone that nothing hit.
        quiet = next(i for i, s in enumerate(samples) if abs(s) > 0.02)
        assert quiet > 0, "it is already sounding at the first sample"
        peak = max(range(len(samples)), key=lambda i: abs(samples[i]))
        assert peak < len(samples) - rate // 20, "the strike is at the end"
        after = samples[peak + rate // 20:]
        assert max(abs(s) for s in after) > 0.02, "it does not ring"
    elif name == "drums.ges":
        # Five sixteenths at 96bpm: kick, silence, hat, silence, snare.  The
        # snare is the noise fold, which is the thing `drums.ges` is for.
        per = rate * 15 // 96
        assert len(samples) > 4 * per, "the window stops before the snare"
        step = lambda i: samples[i * per:(i + 1) * per]
        assert max(abs(s) for s in step(4)) > 0.05, "no snare in the window"
        # Silent to the ear, and not exactly zero: `lowpass` multiplies its
        # state by `1 - k` every sample, so a gate that shuts leaves a
        # geometric tail that approaches zero without arriving.  It matters
        # more than it looks — see `spec/liveaudio.md` stage 4.
        assert max(abs(s) for s in step(1)) < 1e-9, "step 1 should be silent"
    else:
        # **Named rather than fallen into.**  This chain used to end in the
        # `drums.ges` branch as its `else`, so three examples added to
        # `GOLDEN` were silently asked to contain a kick, a hat and a snare
        # at sixteenths of 96 bpm.  A golden without a claim about what its
        # window holds is a golden that pins only its own length.
        raise AssertionError(
            f"{name} is in GOLDEN with nothing said about what its window "
            f"is supposed to contain — add a branch above")


def test_a_golden_buffer_round_trips_exactly():
    """The format has to be lossless, or the comparison above means nothing.

    `repr` of a double is the shortest text that reads back as the same
    double; these are the values that catch a format which is merely
    close — a long decimal, a denormal, the smallest step near 1.0.
    """
    values = [0.0, -0.0, 1.0, 0.1, 1 / 3, 5e-324, 1.0 + 2 ** -52,
              -0.9999999999999999, 2.220446049250313e-16]
    header, back = parse_golden(
        golden_text(values, name="x.ges", rate=8, seconds=0.5))
    assert back == values
    assert [repr(v) for v in back] == [repr(v) for v in values]  # -0.0 too
    assert header["rate"] == "8" and header["samples"] == str(len(values))


def test_the_golden_cli_reuses_the_settings_it_finds(tmp_path):
    """Regenerating must not silently re-render at a different rate.

    An existing `.samples` supplies the rate and duration it was made at,
    so `--golden` with no flags reproduces the same buffer and only the
    numbers can change.
    """
    from gestate.audioperform import main as audio_main

    src = tmp_path / "tone.ges"
    src.write_text("sound : Sig Float\nsound = map (n => 0.25) ticks\n")
    assert audio_main([str(src), "--golden", "--rate", "200",
                       "--seconds", "0.05"]) == 0

    out = tmp_path / "tone.samples"
    header, samples = parse_golden(out.read_text())
    assert (header["rate"], len(samples)) == ("200", 10)

    assert audio_main([str(src), "--golden"]) == 0       # no flags at all
    again, samples_again = parse_golden(out.read_text())
    assert (again, samples_again) == (header, samples)


def test_report_speaks_peak_and_per_bar_rms(tmp_path, capsys):
    """`spec/firstpiece.md`'s missing ears: after an `-o` render,
    `--report` says the peak and each stretch's RMS — on the piece's
    own bar grid when the file states a `bpm`, per honest second when
    it does not.  A constant quarter-amplitude tone is its own oracle:
    peak and every RMS are exactly 0.250."""
    from gestate.audioperform import main as audio_main

    src = tmp_path / "tone.ges"
    src.write_text("bpm : Int\nbpm = 2400\n\n"
                   "sound : Sig Float\nsound = map (n => 0.25) ticks\n")
    out = tmp_path / "tone.wav"
    assert audio_main([str(src), "-o", str(out), "--rate", "200",
                       "--seconds", "0.3", "--report"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "report: peak 0.250" in lines
    # 2400 bpm at 200 Hz is a 20-frame bar; 0.3 s is three of them.
    assert [l for l in lines if "rms" in l] == \
        ["bar   1: rms 0.250", "bar   2: rms 0.250", "bar   3: rms 0.250"]

    # No `bpm` in the file: the grid falls back to seconds and says so,
    # rather than numbering bars of a tempo nothing states.
    src.write_text("sound : Sig Float\nsound = map (n => 0.25) ticks\n")
    assert audio_main([str(src), "-o", str(out), "--rate", "200",
                       "--seconds", "2", "--report"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [l for l in lines if "rms" in l] == \
        ["second   1: rms 0.250", "second   2: rms 0.250"]


def test_report_without_a_render_is_refused():
    """The flag measures a render; playing live it would measure
    nothing, silently."""
    from gestate.audioperform import main as audio_main

    assert audio_main(["whatever.ges", "--report"]) == 1


# ── `week.ges` — the rests are the piece ────────────────────────────────────


def test_the_week_thins_until_it_is_silence(tmp_path):
    """**The claim in the file's header, asserted rather than admired.**

    `examples/audio/week.ges` is one phrase played seven times, losing a
    little more of itself each pass — Monday is eight notes, Sunday is
    one note and seven rests.  Under it a second voice keeps its beat
    unchanged for all seven days: `spec/timer.md`'s two strips as music,
    the hand thinning and the project standing.

    A golden would pin the samples and say nothing about any of that.
    What the piece claims is a **shape**, so the shape is what is
    checked: the sound gets quieter across the week and ends in silence.

    Loosely, on purpose.  Bar to bar it is not monotone — a phrase that
    keeps its first and last note can be louder than the one before it,
    which is the piece working and not a fault — so what is asserted is
    the arc: the end is well under the beginning, and the last stretch is
    nothing at all.

    Rendered through `audioperform` rather than `render`, because a
    scored program needs `gestate/music.ges` prepended and only the
    performer does that.
    """
    from gestate.audioperform import main as audio_main

    out = tmp_path / "week.wav"
    assert audio_main([str(AUDIO_DIR / "week.ges"), "-o", str(out),
                       "--rate", "8000", "--seconds", "56"]) == 0

    with wave.open(str(out), "rb") as w:
        frames = w.readframes(w.getnframes())
    xs = struct.unpack(f"<{len(frames) // 2}h", frames)

    # **Four-second windows, not bars**, and placed by where the score
    # actually is: the piece is 50.9 s long, so the window that has to be
    # silent is the one *after* it — Sunday's single note is allowed all
    # the tail its release asks for.
    rate = 8000

    def rms(a: int, b: int) -> float:
        chunk = xs[a * rate:b * rate]
        return (sum(float(x) * x for x in chunk) / max(1, len(chunk))) ** 0.5

    monday, sunday, after = rms(0, 4), rms(48, 52), rms(52, 56)
    assert monday > 5000.0, f"Monday is a full phrase, got {monday:.0f}"
    assert sunday < monday / 2, (
        f"the week does not thin: {monday:.0f} on Monday, "
        f"{sunday:.0f} on Sunday")
    assert after == 0.0, f"and then nothing at all, got {after:.1f}"


# ── `blues.ges` — a form, and a shuffle that is arithmetic ──────────────────


#: `music.ges`'s `ticksPerBeat`, and four beats to the bar.  Spelled here
#: rather than imported because what these assertions are *for* is that
#: the piece's own arithmetic lands on whole ticks: a swung eighth is a
#: third of a beat, and a third of 96 is 32.
BLUES_BEAT = 96
BLUES_BAR = 4 * BLUES_BEAT


def test_the_blues_writes_its_phrase_once():
    """**The claim in the file's header, asserted rather than admired.**

    `examples/audio/blues.ges` says two things about itself that are not
    matters of taste, and a golden of the samples would check neither.

    **One: the form is written once.**  A twelve-bar blues is AAB — a
    phrase, the same phrase again over a different chord, then the
    answer — and the file spells that `phrase ++ phrase ++ answer`
    rather than writing the lick out twice.  So bars 1–4 and bars 5–8 of
    the lead must be the *same notes at the same offsets*, and if
    somebody ever edits one statement of the phrase into a copy of
    itself this fails and says so.  That is the whole argument the
    example exists to make: a repeat is a function of a score, not a
    length kept in step by hand.

    **Two: the shuffle is arithmetic.**  `swung a b = ((a |* 2) ++ b) |/
    3` — stretch the pair to three beats, give the first note two of
    them, shrink back by three.  A swung eighth is therefore exactly two
    thirds and one third of a beat, on whole ticks, and nothing in the
    renderer knows what swing is.

    The note counts are checked too, per bank, because each part's
    length is independent: the piece's duration is the *longest* part,
    so a lead one bar short would not move it and nothing else here
    would notice.
    """
    from collections import Counter

    from gestate.audioscore import perform_voices

    bpm, events = perform_voices((AUDIO_DIR / "blues.ges").read_text(),
                                 "", 4000, 0)
    assert bpm == 104

    # Three choruses of twelve bars: the bass walks four notes a bar, the
    # comp is four dyads a bar, and the lead is 12 + 12 + 13 — the answer
    # has one phrase-length more than the call because it lands.
    assert Counter(e[2] for e in events) == \
        {"bass": 4 * 36, "comp": 8 * 36, "lead": (12 + 12 + 13) * 3}

    lead = [e for e in events if e[2] == "lead"]
    call = [(a, b, ns) for a, b, _, ns in lead if a < 4 * BLUES_BAR]
    again = [(a - 4 * BLUES_BAR, b - 4 * BLUES_BAR, ns)
             for a, b, _, ns in lead
             if 4 * BLUES_BAR <= a < 8 * BLUES_BAR]
    assert call and call == again

    # The first two notes of the piece's first swung pair: two thirds of
    # a beat, then one third, back to back and on whole ticks.
    (a0, b0, _), (a1, b1, _) = call[0], call[1]
    assert (b0 - a0, b1 - a1) == (64, 32)
    assert a0 == 0 and a1 == b0 and b1 == BLUES_BEAT


# ── `crossroads.ges` — three arrivals on the same two bars ──────────────────


def test_the_crossroads_lands_three_different_ways():
    """**The header's argument, asserted rather than admired.**

    `examples/audio/crossroads.ges` is ABA, and it says the three
    sections end on the *same dominant* and differ only in what comes
    after it.  That is a claim about pitch classes in three bars, and a
    golden of the samples would check none of it.

    **Bar 8, open.**  The chord is home and the melody is not: the lead
    holds D, the flat seventh, over an E7.

    **Bar 16, deceptive.**  The lead lands on E — on the downbeat, held
    the whole bar — and the band lands on C♯ minor under it.  So the
    melody note is the one bar 24 also ends on, and the difference is
    entirely underneath it.  The bass root moves *down* a minor third
    rather than up a sixth, which is the header's reason for spelling
    C♯ below the tonic.

    **Bar 24, perfect.**  B7 to E, the bass leaping the fifth down into
    the root, and the last chord a plain major triad — no D anywhere in
    it, in a piece whose every other chord has a flat seventh.  That
    last one is asserted across *all* the bar's banks, because a
    seventh left in by the comp would undo it silently.

    **And the stop-time is holes.**  Bars 17–21 have exactly one attack
    per bank on the downbeat and nothing after it — for the bass, the
    comp and all three drums at once, which is what makes it a hole
    rather than a thin bar — while the lead plays on through.
    """
    from gestate.audioscore import perform_voices

    bar = BLUES_BAR
    bpm, events = perform_voices((AUDIO_DIR / "crossroads.ges").read_text(),
                                 "", 4000, 0)
    assert bpm == 96
    assert max(e[1] for e in events) == 24 * bar        # three eights

    def keys(bank, n):
        """The key numbers bank `bank` attacks during bar `n` (1-based)."""
        return sorted(k for e in events if e[2] == bank
                      and (n - 1) * bar <= e[0] < n * bar
                      for k, v in e[3])

    def classes(n):
        return {k % 12 for b in ("bass", "comp", "lead") for k in keys(b, n)}

    # Bar 8: one lead attack, D held for two beats, over the tonic's
    # own root — the chord is home and the note is not.
    assert keys("lead", 8) == [74]
    assert keys("bass", 8)[0] % 12 == 4                 # still E

    # Bar 16: one lead note, E, and the band on C♯ minor — C♯ E G♯ and
    # nothing else, with the dominant's B gone from every part.
    assert keys("lead", 16) == [76]
    assert keys("bass", 16) == [37]
    assert keys("comp", 16) == [49, 52, 56]
    assert classes(16) == {1, 4, 8}

    # Bar 24: the same melody note an octave down, and E major under it.
    assert keys("lead", 24) == [64]
    assert keys("bass", 24) == [40]
    assert keys("comp", 24) == [52, 56, 59]
    assert classes(24) == {4, 8, 11}                    # no D: no seventh

    # ...and the bass leapt a fifth *down* into it: bar 23 is the only
    # dominant bar in the piece that *ends* on its own root, so the last
    # thing under the melody before home is B, and the next is E.
    b7 = [e for e in events if e[2] == "bass" and 22 * bar <= e[0] < 23 * bar]
    assert max(b7, key=lambda e: e[0])[3] == ((47, 96),)

    # Bars 17-21: five holes.  Every bank but the lead speaks once, on
    # the one — the comp's dyad is two notes and still one *moment* —
    # and says nothing for the remaining three beats.
    for n in range(17, 22):
        for bank in ("bass", "comp", "kick", "snare", "ride"):
            assert sorted({e[0] - (n - 1) * bar for e in events
                           if e[2] == bank
                           and (n - 1) * bar <= e[0] < n * bar}) == [0], (n, bank)
        assert len(keys("lead", n)) > 3, n

    # And bar 22 is the band walking back in, still inside the chorus.
    assert len(keys("bass", 22)) == 3 and len(keys("ride", 22)) == 8


# ── `perjantai.ges` — a Friday blues that goes quiet, then stops ─────────────


def test_the_friday_blues_goes_quiet_then_stops():
    """**The header's three claims, asserted.**

    `examples/audio/perjantai.ges` says its second chorus is the first
    one with the comp out, the lead an octave down and everything
    softer; that its third opens in stop-time, the band hitting the one
    and nothing else for four bars; and that every eighth note is swung
    by the same arithmetic as `blues.ges`.  None of those is a matter of
    taste, and none would be checked by a golden of the samples.
    """
    from gestate.audioscore import perform_voices

    bpm, events = perform_voices((AUDIO_DIR / "perjantai.ges").read_text(),
                                 "", 4000, 0)
    assert bpm == 92
    chorus = 12 * BLUES_BAR

    # Chorus two is chorus one, twelve bars later, an octave down, at
    # two thirds of the velocity — and the comp is silent in it.
    lead = [e for e in events if e[2] == "lead"]
    first = [(a, b, ns) for a, b, _, ns in lead if a < chorus]
    second = [(a - chorus, b - chorus, ns) for a, b, _, ns in lead
              if chorus <= a < 2 * chorus]
    assert first and len(first) == len(second)
    for (a0, b0, n0), (a1, b1, n1) in zip(first, second):
        assert (a0, b0) == (a1, b1)
        assert n1 == tuple((k - 12, v * 2 // 3) for k, v in n0)
    assert not [e for e in events
                if e[2] == "comp" and chorus <= e[0] < 2 * chorus]

    # Stop-time: bars 25-28 have one bass note each, on the one.
    stop = [e[0] for e in events
            if e[2] == "bass" and 2 * chorus <= e[0] < 2 * chorus + 4 * BLUES_BAR]
    assert stop == [2 * chorus + i * BLUES_BAR for i in range(4)]

    # The first swung pair: two thirds of a beat, then one third.
    (a0, b0, _), (a1, b1, _) = first[0], first[1]
    assert (b0 - a0, b1 - a1) == (64, 32) and a1 == b0

    # Three choruses and a six-beat tag, and the bass has the last word.
    assert max(e[1] for e in events) == 3 * chorus + 6 * BLUES_BEAT


# ── `tiksi.ges` — two sevens, a humppa, and a silence ────────────────────────


def test_tiksi_counts_its_sevens():
    """**What the file says about its bars, measured in ticks.**

    `examples/audio/tiksi.ges` has no time signature anywhere in it —
    gestate has none — and claims three things about the meter its
    durations imply.  The refrain is in 7/8: the bass riff is seven
    eighths and the bars are three and a half beats long.  The section
    after it is in 7/4 and its riff's *lowest note lands on beat five*,
    which is the mechanism that groups the seven as 4+3 without an
    accent.  And the humppa carries Timo's beat exactly as he gave it:
    kick on sixteenths 1, 5 and 8, snare on 3 and 7.

    Plus the one claim that is about silence: the fourth observation,
    *Ystävät (0)*, has nothing in it but the tick and a low E.
    """
    from gestate.audioscore import perform_voices

    beat = BLUES_BEAT
    bpm, events = perform_voices((AUDIO_DIR / "tiksi.ges").read_text(),
                                 "", 4000, 0)
    assert bpm == 120

    def onsets(bank, lo, hi):
        return sorted(e[0] for e in events if e[2] == bank and lo <= e[0] < hi)

    # Ystävät (0): beats 120-128, the tick on each bar's one, the bass, nothing else.
    lo, hi = 120 * beat, 128 * beat
    assert {e[2] for e in events if lo <= e[0] < hi} == {"tick", "bass"}
    assert onsets("tick", lo, hi) == [lo, lo + 4 * beat]

    # Lukemat!: beats 128-184, sixteen bars of seven eighths.
    lo, hi = 128 * beat, 184 * beat
    bar7_8 = 7 * beat // 2
    assert onsets("bass", lo, hi) == \
        [lo + i * bar7_8 + j * (beat // 2) for i in range(16) for j in range(7)]

    # The other seven: beats 184-240, eight bars of 7/4, and in every bar
    # the bass's lowest note starts on beat five.
    lo, hi = 184 * beat, 240 * beat
    for i in range(8):
        bar = lo + i * 7 * beat
        notes = [(e[0], e[3][0][0]) for e in events
                 if e[2] == "bass" and bar <= e[0] < bar + 7 * beat]
        assert min(notes, key=lambda n: n[1])[0] == bar + 4 * beat

    # Humppa: beats 240-304.  Timo's beat, in sixteenths over two beats.
    lo, hi = 240 * beat, 304 * beat
    sixteenth, cell = beat // 4, 2 * beat
    assert {(o - lo) % cell for o in onsets("kick", lo, hi)} == \
        {0, 4 * sixteenth, 7 * sixteenth}
    assert {(o - lo) % cell for o in onsets("snare", lo, hi)} == \
        {2 * sixteenth, 6 * sixteenth}

    # Merkitään: one hit, and a tick alone four beats later, the last thing.
    last = max(events, key=lambda e: e[1])
    assert last[2] == "tick" and last[1] == 341 * beat


# ── `together.ges` — the first piece made together ───────────────────────────


def test_together_stops_calms_and_lands_major():
    """**The header's form, asserted.**

    `examples/audio/together.ges` claims a shape: five bars of Henri's
    phrases said twice before they vary, a stop-bar holding a bare half
    cadence with a beat of true silence, an eight-bar calm whose first
    half drops the hats and where the fast trill returns as an ornament,
    and a picardy third to land a dorian piece.  None of that is a
    matter of taste, and none would be checked by a golden.
    """
    from gestate.audioscore import perform_voices

    beat = BLUES_BEAT
    bar = 4 * beat
    bpm, events = perform_voices((AUDIO_DIR / "together.ges").read_text(),
                                 "", 4000, 0)
    assert bpm == 96

    # Twenty bars, and the final pad chord rings to the very last tick.
    assert max(e[1] for e in events) == 20 * bar

    # His intro bar is said again, note for note, one bar later.
    lead = [e for e in events if e[2] == "lead"]
    first = [(a, b, ns) for a, b, _, ns in lead if a < bar]
    second = [(a - bar, b - bar, ns) for a, b, _, ns in lead
              if bar <= a < 2 * bar]
    assert first and first == second

    # The trill: eight notes of an eighth of a beat inside one beat,
    # in his intro bar — and again, gentled, in the third calm bar.
    def trill(lo, hi):
        return [e for e in lead
                if lo <= e[0] < hi and e[1] - e[0] == beat // 8]
    assert len(trill(0, bar)) == 8
    assert len(trill(12 * bar, 13 * bar)) == 8

    # The stop: bar six holds pad and bass only, three beats each,
    # and the fourth beat is silence.
    stopping = [e for e in events if 5 * bar <= e[0] < 6 * bar]
    assert {e[2] for e in stopping} == {"pad", "bass"}
    assert max(e[1] for e in stopping) == 5 * bar + 3 * beat

    # The calm's first half: no snare, no hats, one soft kick a bar.
    calm = [e for e in events if 10 * bar <= e[0] < 14 * bar]
    assert not [e for e in calm if e[2] in ("snare", "hat")]
    assert sorted(e[0] for e in calm if e[2] == "kick") == \
        [10 * bar + i * bar for i in range(4)]

    # The landing is major: the last pad chord carries F sharp in two
    # octaves, and no F natural sounds anywhere in the final two bars.
    ending = [e for e in events if 18 * bar <= e[0]]
    keys = {k for e in ending if e[2] == "pad" for k, v in e[3]}
    assert {54, 66} <= keys
    assert not [k for e in ending for k, v in e[3] if k in (53, 65)]


# ── `slipstream.ges` — 174 BPM drum & bass in F minor ────────────────────────


def test_slipstream_holds_its_dnb_form():
    """**The header's form, asserted.**

    `examples/audio/slipstream.ges` claims 64 bars at 174 BPM across six
    sections: intro, build, drop 1, a drumless modulated breakdown that
    halts on a half-cadence breath, a ride-driven drop 2, and an outro,
    with the glassy FM arp carrying through every section.
    """
    from gestate.audioscore import perform_voices

    beat = BLUES_BEAT
    bar = 4 * beat
    bpm, events = perform_voices((AUDIO_DIR / "slipstream.ges").read_text(),
                                 "", 4000, 0)
    assert bpm == 174

    # Section crash landmarks: Drop 1 (16, 24), Breakdown (32),
    # Drop 2 (44, 52), Outro (60).
    crashes = sorted(e[0] // bar for e in events if e[2] == "crash")
    assert crashes == [16, 24, 32, 44, 52, 60]

    # Through-line: the arp speaks in all six sections.
    sections = [(0, 8), (8, 16), (16, 32), (32, 44), (44, 60), (60, 64)]
    for lo, hi in sections:
        assert any(e[2] == "arp" and lo * bar <= e[0] < hi * bar
                   for e in events), f"arp silent in bars {lo}..{hi}"

    # Binary contrast: breakdown bars 33..40 (0-based 32..40) have no kick,
    # snare, hat, or Reese.
    calm = [e for e in events if 32 * bar <= e[0] < 40 * bar]
    assert not [e for e in calm if e[2] in ("kick", "snare", "hat", "reese")]

    # Hard half-bar breath right before Drop 2 (last two beats of bar 44,
    # 0-based 43): no new onsets in beats 2.5..4.
    assert not [e for e in events if 43 * bar + 2 * beat <= e[0] < 44 * bar]

    # Ride shimmer belongs exclusively to Drop 2 (bars 44..60).
    rides = [e for e in events if e[2] == "ride"]
    assert rides and all(44 * bar <= e[0] < 60 * bar for e in rides)


# ── `stillwater.ges` — a slow 3/4 chamber waltz with rubato ──────────────────


def test_stillwater_breathes_in_three():
    """**The header's form, asserted.**

    `examples/audio/stillwater.ges` is the opposite of drum & bass:
    forty-eight bars of 3/4 with written `tempoShape` rubato and a final
    ritardando, five acoustic/chamber banks (zero drums), a harp
    through-line across all six sections, an F-major chromatic mediant
    middle section, and two beats of stillness after the middle cadence.
    """
    from gestate.audioscore import perform_voices
    from gestate.tempo import TempoEnvelope

    beat = BLUES_BEAT
    bar = 3 * beat                                  # 3/4 triple time
    tempo, events = perform_voices((AUDIO_DIR / "stillwater.ges").read_text(),
                                   "", 4000, 0)

    # Written `tempoShape` produces a real TempoEnvelope whose coda
    # genuinely stretches past steady 72 BPM (18 beats > 15.0 seconds).
    assert isinstance(tempo, TempoEnvelope)
    assert tempo.time_at(144.0) - tempo.time_at(126.0) > 16.5

    # Five chamber banks, zero drums.
    assert {e[2] for e in events} == {"cello", "contra", "felt", "flute", "harp"}

    # Harp carries the through-line across all six sections.
    sections = [(0, 4), (4, 16), (16, 24), (24, 34), (34, 42), (42, 48)]
    for lo, hi in sections:
        assert any(e[2] == "harp" and lo * bar <= e[0] < hi * bar
                   for e in events), f"harp silent in 3/4 bars {lo}..{hi}"

    # Section C (3/4 bars 24..28) modulates to F major (F natural & Bb present,
    # no F sharp).
    fmaj = [e for e in events if 24 * bar <= e[0] < 28 * bar]
    pcs = {k % 12 for e in fmaj for k, _v in e[3]}
    assert {5, 10} <= pcs and 6 not in pcs

    # Middle breath: beats 1..2 of 3/4 bar 34 (0-based bar 33) have zero onsets.
    assert not [e for e in events if 33 * bar <= e[0] < 33 * bar + 2 * beat]
