from app.core.pii_masker import mask_pii


def test_masker_preserves_generic_cif_term_in_guidance() -> None:
    assert mask_pii("Please Suspend The CIF Using CUMMSUSP") == (
        "Please Suspend The CIF Using CUMMSUSP"
    )


def test_masker_removes_cif_number_but_preserves_label() -> None:
    assert mask_pii("Please suspend CIF 1234567890 using CUMMSUSP") == (
        "Please suspend using CUMMSUSP"
    )


def test_masker_removes_delimited_alphanumeric_cif() -> None:
    assert mask_pii("Please suspend CIF: ABC12345 using CUMMSUSP") == (
        "Please suspend using CUMMSUSP"
    )


def test_masker_preserves_email_contact_addresses() -> None:
    text = "Please send email at cybercrimecell@pnb.bank.in and frmd@pnb.bank.in"

    assert mask_pii(text) == text


def test_masker_preserves_numeric_email_local_part() -> None:
    email = "1234567890@pnb.bank.in"

    assert mask_pii(f"Please contact {email}") == f"Please contact {email}"


def test_masker_preserves_circular_reference_numbers() -> None:
    text = (
        "To resolve the issue, please check and update the browser settings "
        "as per Circular No — ITD/CBS/123456/2024."
    )

    assert mask_pii(text) == text


def test_masker_preserves_circular_reference_with_numeric_only_value() -> None:
    text = "Please follow Circular No. 1234567890 for the required settings."

    assert mask_pii(text) == text


def test_masker_still_removes_numeric_account_numbers_outside_circular_reference() -> None:
    assert mask_pii(
        "Please follow Circular No. 1234567890 and check account number 9876543210."
    ) == "Please follow Circular No. 1234567890 and check."
