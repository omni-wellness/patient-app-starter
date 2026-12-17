----------------------- MODULE PatientIntake -----------------------
EXTENDS Naturals

CONSTANT BindBeforeBurn
VARIABLES destination, verdict, state, current, linked, active, challenge,
          ticket, releases, invalidRelease, visibleTo, stolen

vars == <<destination, verdict, state, current, linked, active, challenge,
          ticket, releases, invalidRelease, visibleTo, stolen>>
states == {"empty", "pending", "saved", "approved", "rejected"}
actors == {"owner", "other"}
members == {"patient", "peer", "outsider"}
subjects == [m \in members |-> IF m = "patient" THEN 1 ELSE 2]
clinic == {"patient", "peer"}
Init ==
    /\ destination \in {"sqlite", "ehr"}
    /\ verdict \in {"clean", "suspicious", "unavailable"}
    /\ state = "empty"
    /\ current = TRUE /\ linked = TRUE /\ active = TRUE
    /\ challenge = "none" /\ ticket = "none"
    /\ releases = 0 /\ invalidRelease = FALSE /\ visibleTo = {} /\ stolen = FALSE

Submit ==
    /\ current /\ state = "empty"
    /\ destination = "sqlite" \/ linked
    /\ state' = IF destination = "sqlite" /\ verdict = "clean" THEN "saved" ELSE "pending"
    /\ UNCHANGED <<destination, verdict, current, linked, active, challenge,
                   ticket, releases, invalidRelease, visibleTo, stolen>>

Read(m) ==
    LET rows == IF state = "empty" THEN {} ELSE {[subject |-> 1, version |-> 1]}
        version == IF current THEN 1 ELSE 2
        matches == {r \in rows : r.subject = subjects[m] /\ r.version = version}
    IN /\ visibleTo' = IF m \in clinic /\ matches # {} THEN visibleTo \cup {m} ELSE visibleTo
       /\ UNCHANGED <<destination, verdict, state, current, linked, active, challenge,
                      ticket, releases, invalidRelease, stolen>>

OpenInbox ==
    /\ state = "pending" /\ active /\ current /\ challenge = "none"
    /\ challenge' = "fresh"
    /\ UNCHANGED <<destination, verdict, state, current, linked, active, ticket,
                   releases, invalidRelease, visibleTo, stolen>>

Decide(who, approves, matches) ==
    LET valid == who = "owner" /\ matches /\ active /\ current
        accepted == valid /\ (~approves \/ destination = "sqlite" \/ linked)
    IN /\ state = "pending" /\ challenge = "fresh"
       /\ challenge' = IF BindBeforeBurn /\ who # "owner" THEN challenge ELSE "used"
       /\ stolen' = (stolen \/ (who # "owner" /\ challenge' = "used"))
       /\ state' = IF ~accepted THEN state ELSE
                      IF ~approves THEN "rejected" ELSE
                      IF destination = "sqlite" THEN "saved" ELSE "approved"
       /\ ticket' = IF state' = "approved" THEN "fresh" ELSE ticket
       /\ UNCHANGED <<destination, verdict, current, linked, active, releases,
                      invalidRelease, visibleTo>>

Claim(who) ==
    /\ ticket = "fresh" /\ who = "owner"
    /\ ticket' = IF active THEN "checking" ELSE "used"
    /\ UNCHANGED <<destination, verdict, state, current, linked, active, challenge,
                   releases, invalidRelease, visibleTo, stolen>>

Collect(digestMatches) ==
    LET deliver == active /\ current /\ linked /\ digestMatches /\ state = "approved"
    IN /\ ticket = "checking"
       /\ ticket' = "used"
       /\ releases' = IF deliver THEN releases + 1 ELSE releases
       /\ invalidRelease' = (invalidRelease \/ (releases' > releases /\
            ~(current /\ linked /\ active /\ digestMatches /\ state = "approved" /\ destination = "ehr")))
       /\ UNCHANGED <<destination, verdict, state, current, linked, active, challenge, visibleTo, stolen>>

Invalidate ==
    /\ \/ /\ current /\ current' = FALSE /\ UNCHANGED <<linked, active, challenge, ticket>>
       \/ /\ linked /\ linked' = FALSE /\ UNCHANGED <<current, active, challenge, ticket>>
       \/ /\ active /\ active' = FALSE /\ UNCHANGED <<current, linked, challenge, ticket>>
       \/ /\ challenge = "fresh" /\ challenge' = "expired" /\ UNCHANGED <<current, linked, active, ticket>>
       \/ /\ ticket \in {"fresh", "checking"} /\ ticket' = "expired" /\ UNCHANGED <<current, linked, active, challenge>>
    /\ UNCHANGED <<destination, verdict, state, releases, invalidRelease, visibleTo, stolen>>

Next ==
    \/ Submit \/ Invalidate \/ OpenInbox
    \/ \E m \in members : Read(m)
    \/ \E w \in actors, a \in BOOLEAN, d \in BOOLEAN : Decide(w,a,d) \/ Claim(w) \/ Collect(d)

Spec == Init /\ [][Next]_vars
TypeOK == /\ state \in states /\ releases \in Nat
          /\ {current, linked, active, invalidRelease, stolen} \subseteq BOOLEAN
          /\ {challenge, ticket} \subseteq {"none", "fresh", "checking", "used", "expired"}
OnlyMyAnswers == visibleTo \subseteq {"patient"}
OnlyOwnerConsumes == ~stolen
SafeHandoff == ~invalidRelease /\ releases <= 1
HeldForReview == state = "saved" => destination = "sqlite" /\ (verdict = "clean" \/ challenge = "used")
ChartNeedsApproval == ticket # "none" => state = "approved" /\ challenge = "used" /\ destination = "ehr"
DeclaredMoves == [][state' # state =>
    (state = "empty" /\ state' \in {"pending","saved"}) \/
    (state = "pending" /\ state' \in {"approved","saved","rejected"})]_vars
NoHandoff == releases = 0
====================================================================
