import pytest

from budget.categorization.categorizer import categorize

CASES = [
    ("COSTCO WHOLESAL", "Grocery"),
    ("AIR CANADA  0142325808131", "Travel"),
    ("SHELL C12389", "Transportation"),
    ("AMAZON* BS5DA2D10", "Shopping"),
    ("TIM HORTONS #3351", "DineOut"),
    ("NETFLIX.COM", "Entertainment"),
    ("UDEMY COURSE PAYMENT", "Education"),
    ("PTS TO:  94486735306", "Ignore"),
    ("MONTHLY ACCOUNT FEE", "Ignore"),
    ("ACCT BAL REBATE", "Ignore"),
    ("B.C. HYDRO-PAP   BPY", "Utilities"),
    ("TD MHA PPP       TFS", "Savings"),
    ("TD MHA PPP       INV", "Savings"),
    ("E-TRANSFER ***F5P", "Misc"),  # incoming e-transfer: NOT ignored (can be income)
    ("SEND E-TFR ***4QF", "Ignore"),  # outgoing transfer still ignored
    ("LI520 TFR-TO C/C", "Ignore"),
    ("PAYPAL *SUPPSOURCE", "Misc"),
]


@pytest.mark.parametrize("description,expected", CASES)
def test_categorize(description, expected):
    assert categorize(description) == expected
