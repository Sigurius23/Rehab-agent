# Tape measurements for the tissue model

The person model's regional fat and lean estimate (`plan/nodes/tissue-animation.md`) takes four circumferences,
plus height and weight. They are the measurements of the NHANES body-measures examination, whose DXA data the model
is trained on, so they have to be taken **the way NHANES takes them**. Source: NHANES Body Measures Procedures
Manual, 2005 (CDC, public domain), sections 3.3.1.4–3.3.1.8; the protocol below follows it, adapted for doing it at
home with one helper.

**Status:** this protocol has not been tested at home. How far self- or helper-measured values differ from a trained
examiner's is not measured here; repeat each measurement and use the average.

What published studies say about self-measurement (checked 2026-12-06): waist is reliable when people follow written
instructions (self vs technician ICC 0.97, mean difference under 0.2 cm, 41 women; Barrios et al., BMC Med Res
Methodol 2016). Upper arm and calf are weaker (ICC down to 0.71 for the upper arm, and self-measured calf reads low
in larger calves; Kushi et al. 1988, postmenopausal women by mail). No study of self-measured thigh was found. Hence
the helper for arm and thigh, and repeat measurements.

## What you need
- A flexible, non-stretch tape measure (fibreglass or steel), in centimetres.
- A washable skin marker or eyeliner pencil.
- A helper for the arm and thigh, a mirror for the waist.
- Light clothing; the tape always goes on bare skin.

## General rules (all four)
- **Right side of the body.**
- The tape lies **flat on the skin, snug, without pressing** into it.
- Read to the nearest **0.1 cm**. Take each measurement **twice**; if the two differ by more than 1 cm, take a third,
  and record the average of the two closest.
- Same time of day each time (morning, before eating, is best for tracking).

## 1. Waist (abdominal) circumference: NHANES `BMXWAIST`
1. Stand upright, feet together, clothing lowered below the hip bones.
2. Feel for the top of the **right hip bone** (iliac crest) at the side of the body.
3. Mark a short horizontal line **just above its highest point at the side**, on the line running down from the armpit.
4. Put the tape around the trunk **horizontally** at that mark. Check in the mirror that it is level all round.
5. Read at the **end of a normal breath out**, without pulling the stomach in.

This is **not** the narrowest point of the waist and not the navel level; it is usually lower than either.

## 2. Thigh circumference: NHANES `BMXTHICR`
1. Sitting, find the **crease of the groin** (just below the bony point at the front of the hip) and the **top edge
   of the kneecap**.
2. Measure the distance between them along the front of the thigh, and mark the **midpoint**.
3. Stand with most of your weight on the left leg, the right leg slightly forward, knee slightly bent, both soles
   flat (hold onto something).
4. The helper puts the tape around the thigh at the mark, **perpendicular to the thigh** (not horizontal).

## 3. Calf circumference: NHANES `BMXCALF` (maximal)
1. Sit with the right foot flat on the floor, the calf relaxed.
2. Put the tape around the calf **perpendicular to the shin** and slide it up and down until it reads the **largest**
   value.

## 4. Upper arm circumference: NHANES `BMXARMC`
1. Stand upright, right elbow bent at 90°, palm up.
2. The helper finds the **top back corner of the shoulder blade's outer edge** (acromion) and the **tip of the elbow**
   (olecranon), measures between them down the back of the arm, and marks the **midpoint**.
3. Let the arm **hang loosely**, shoulders relaxed, muscle not tensed.
4. Tape around the arm at the mark, perpendicular to the arm.

## Also needed
- **Height** without shoes, standing against a wall, heels together, looking straight ahead, in cm.
- **Weight** on a scale, light clothing, in kg.

## Recording
One line per session: date, height, weight, the four circumferences (each the average), who measured, and anything
unusual (after training, after a meal). These go into the person folder; they are personal data and stay out of the
repository.
