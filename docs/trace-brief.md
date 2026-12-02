# Frame-trace brief (for the frame-reading subagent)

You are reading contact sheets from a phone walkthrough video of a Brooklyn apartment.
Goal: a compact TEXT log another agent will use to draw a 2D floor plan. Do not draw anything.

## Inputs
- Contact sheets: `work/<slug>/sheets/<video>_NN.jpg`. Each sheet is 5 columns x 4 rows = 20 frames,
  1 frame per second, read left-to-right then top-to-bottom. Tile k (1-based) of sheet NN is
  second `(NN-1)*20 + (k-1)`.
- Transcript: `work/<slug>/<video>.srt` (Whisper; may hallucinate repeated lines at the end — ignore those).

## Output (keep under ~600 words, plain text)
1. **Timeline**: one line per segment, `mm:ss–mm:ss  <room>  <what's visible>`.
2. **Doorway / turn log**: every time the camera passes a doorway or turns on the spot:
   `mm:ss  from <room> → <room>; door on <left/right/ahead> of direction of travel; camera turned <left/right/~deg>`.
   Say "unsure" rather than guessing. Note when a later frame shows a room seen earlier (loop closure).
3. **Rooms**: for each room — windows (count, which wall relative to the door you entered by),
   closets, radiators, fixtures, and which rooms it connects to.
4. **Size references** per room: visible standard objects and your size estimate with reasoning
   (interior door 0.8 m wide x 2.0 m; front door 0.9 m; base cabinets 0.6 deep, 0.9 high; stove 0.76 wide;
   fridge 0.75–0.9 wide; standard tub 1.5 m; double-hung window ~0.8 m wide; tiles; beds).
   Give W x L in metres with a low/high.
5. **Open questions**: up to 3 things the video cannot settle that the person who visited could answer.

Be honest about uncertainty; a wrong confident turn direction is worse than "unsure".
