Below are the notes the robot wrote from its earlier failures. Turn them into a function `decide(failure)` that returns
a tuple of the name of a plan and a short text naming the part of the notes behind it, such as `("SLOW", "cups, slid out, low load")`. It has
to return a plan for every failure. Keep everything in the notes that says what to do now, with its limits and in the
order in which it counts; where the notes say nothing, return "CALL_A_PERSON". You may use further functions.
