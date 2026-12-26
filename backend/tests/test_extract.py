from app.extract import extract_location


def test_extract_building_hinglish_alias() -> None:
    loc = extract_location("Hostel B ke third floor par paani nahi aa raha")
    assert loc.building == "Hostel B"
    assert loc.floor == "3"
    assert loc.room is None


def test_extract_building_short_alias_and_devanagari() -> None:
    loc_hi = extract_location("हॉस्टल C दूसरे फ्लोर के कॉरिडोर में कचरा पड़ा है")
    assert loc_hi.building == "Hostel C"
    assert loc_hi.floor == "2"

    loc_short = extract_location("wifi ni chal rha lib me, exam kal hai")
    assert loc_short.building == "Library"
    assert loc_short.floor is None
    assert loc_short.room is None


def test_extract_floor_ground_and_numeric() -> None:
    loc_ground = extract_location("Hostel D ground floor washroom me badboo aa rahi hai")
    assert loc_ground.building == "Hostel D"
    assert loc_ground.floor == "Ground"

    loc_num = extract_location("Academic Block 2nd floor gents washroom flush jammed")
    assert loc_num.building == "Academic Block"
    assert loc_num.floor == "2"


def test_extract_room_explicit_and_shorthand() -> None:
    loc_explicit = extract_location("Room 214 ka fan band ho gaya hai, bahut garmi hai")
    assert loc_explicit.room == "214"
    assert loc_explicit.floor == "2"  # inferred from 3-digit room number
    assert loc_explicit.building is None

    loc_alpha = extract_location("Hostel A room B-305 ki window crack hai")
    assert loc_alpha.building == "Hostel A"
    assert loc_alpha.room == "B-305"
    assert loc_alpha.floor == "3"  # inferred from 3-digit room number

    loc_short = extract_location("Academic Block 109 ka AC baar baar MCB gira raha hai")
    assert loc_short.building == "Academic Block"
    assert loc_short.room == "109"
    assert loc_short.floor == "1"  # inferred from 3-digit room number


def test_extract_building_precedence_over_facility_alias() -> None:
    # Regression test for seed row id=103 ("Hostel D night mess ...")
    loc = extract_location("Hostel D night mess me chai ka doodh fata hua tha, smell aa rahi thi")
    assert loc.building == "Hostel D"


def test_extract_explicit_floor_wins_and_no_infer_on_two_digit_room() -> None:
    loc_explicit = extract_location("Hostel B 1st floor room 214 me paani nahi aa raha")
    assert loc_explicit.building == "Hostel B"
    assert loc_explicit.floor == "1"
    assert loc_explicit.room == "214"

    loc_two_digit = extract_location("Hostel C room 12 me light band hai")
    assert loc_two_digit.room == "12"
    assert loc_two_digit.floor is None


def test_extract_no_location() -> None:
    loc = extract_location("wifi bilkul nahi chal raha subah se, zoom class cut rahi hai")
    assert loc.building is None
    assert loc.floor is None
    assert loc.room is None


def test_extract_does_not_false_match_substring() -> None:
    loc = extract_location("raat ko hostel corridor me ek anjaan aadmi ghoom raha tha")
    assert loc.building is None
