----------------------- MODULE PatientBalance -----------------------
EXTENDS Naturals
CONSTANTS FullCapture, ProtectReceipt
VARIABLES row, seen, everPaid, incomplete, reopened

vars == <<row, seen, everPaid, incomplete, reopened>>
workers == {"return", "sync"}
fresh == [state |-> "due", attempt |-> 0, session |-> FALSE]
Init ==
    /\ row = fresh /\ seen = [w \in workers |-> fresh]
    /\ everPaid = FALSE /\ incomplete = FALSE /\ reopened = FALSE

Checkout ==
    /\ row.state = "due" /\ ~row.session
    /\ row' = [row EXCEPT !.session = TRUE]
    /\ reopened' = (reopened \/ everPaid)
    /\ UNCHANGED <<everPaid, incomplete, seen>>

Read(w) ==
    /\ row.session /\ row.state # "review" /\ seen[w] = fresh
    /\ seen' = [seen EXCEPT ![w] = row]
    /\ UNCHANGED <<row, everPaid, incomplete, reopened>>

responses == {"paid","partial","expired","open","processing","reversal","malformed"}
Outcome(r, reply) ==
    IF reply = "malformed" \/ (reply = "partial" /\ FullCapture) THEN r
    ELSE IF reply \in {"paid","partial"} THEN [r EXCEPT !.state = "paid"]
    ELSE IF reply = "reversal" \/ (ProtectReceipt /\ r.state = "paid") THEN [r EXCEPT !.state = "review"]
    ELSE IF reply = "expired" /\ (r.state = "due" \/ ~ProtectReceipt) THEN
        IF r.attempt < 1 THEN [fresh EXCEPT !.attempt = r.attempt + 1] ELSE r
    ELSE IF reply = "processing" THEN [r EXCEPT !.state = "pending"]
    ELSE IF reply = "open" /\ r.state = "due" THEN r
    ELSE [r EXCEPT !.state = "review"]

Finish(w, reply) ==
    /\ seen[w] # fresh
    /\ LET commit == seen[w] = row
       IN /\ row' = IF commit THEN Outcome(seen[w],reply) ELSE row
          /\ incomplete' = (incomplete \/
                (commit /\ reply = "partial" /\ row.state # "paid" /\ row'.state = "paid"))
    /\ seen' = [seen EXCEPT ![w] = fresh]
    /\ everPaid' = (everPaid \/ row'.state = "paid")
    /\ UNCHANGED reopened

OnHold == row.state = "review" /\ UNCHANGED vars
Next == OnHold \/ Checkout \/ (\E w \in workers : Read(w) \/ (\E r \in responses : Finish(w,r)))
Spec == Init /\ [][Next]_vars
TypeOK == /\ row.state \in {"due","pending","paid","review"}
          /\ row.attempt \in 0..1 /\ row.session \in BOOLEAN
          /\ {everPaid, incomplete, reopened} \subseteq BOOLEAN
NoPartialCredit == ~incomplete
NeverRebill == ~reopened /\ (everPaid => row.state \in {"paid","review"})
DeclaredMoves == [][row.state' # row.state =>
    (row.state = "due" /\ row.state' \in {"paid","pending","review"}) \/
    (row.state = "pending" /\ row.state' \in {"paid","review"}) \/
    (row.state = "paid" /\ row.state' = "review")]_vars
NoReversal == ~(everPaid /\ row.state = "review")
=====================================================================
