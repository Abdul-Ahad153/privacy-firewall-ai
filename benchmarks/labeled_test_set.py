"""Ground-truth labeled test set for benchmarking detection accuracy.

Each case is a sentence plus the exact set of (entity_type, text) pairs a
correct system should find. Types match app.models.schemas.EntityType.
Includes true positives across all entity types, PLUS deliberate negative
cases (sentences with NO PII) to measure false-positive behavior honestly.
"""

# (text, set of (type, exact_substring) expected)
LABELED_CASES: list[tuple[str, set[tuple[str, str]]]] = [
    # --- EMAIL ---
    ("Reach me at john.smith@example.com for details.",
     {("EMAIL", "john.smith@example.com")}),
    ("Send the invoice to billing@acme.co.uk please.",
     {("EMAIL", "billing@acme.co.uk")}),
    ("My work email is a.dupont@sub.company.io",
     {("EMAIL", "a.dupont@sub.company.io")}),

    # --- PHONE ---
    ("Call me at (617) 555-0143 tomorrow.",
     {("PHONE", "(617) 555-0143")}),
    ("You can reach support at 415-555-2671.",
     {("PHONE", "415-555-2671")}),
    ("Dial +1 212 555 0199 for the front desk.",
     {("PHONE", "+1 212 555 0199")}),

    # --- SSN ---
    ("His SSN on file is 123-45-6789.",
     {("SSN", "123-45-6789")}),
    ("The ITIN 987-65-4320 was used for tax filing.",
     {("SSN", "987-65-4320")}),

    # --- CREDIT CARD (Luhn-valid test numbers) ---
    ("Charge card 4111 1111 1111 1111 for the deposit.",
     {("CREDIT_CARD", "4111 1111 1111 1111")}),
    ("Card on file: 5500 0000 0000 0004.",
     {("CREDIT_CARD", "5500 0000 0000 0004")}),

    # --- IP ADDRESS ---
    ("The server at 192.168.1.42 is unreachable.",
     {("IP_ADDRESS", "192.168.1.42")}),
    ("Logs show a login from 10.0.0.255 overnight.",
     {("IP_ADDRESS", "10.0.0.255")}),

    # --- PERSON (NER) ---
    ("John Smith submitted the report yesterday.",
     {("PERSON", "John Smith")}),
    ("Maria Garcia will lead the onboarding call.",
     {("PERSON", "Maria Garcia")}),
    ("Please cc Adnan Syed on this thread.",
     {("PERSON", "Adnan Syed")}),

    # --- LOCATION (NER) ---
    ("The office relocated to Boston last spring.",
     {("LOCATION", "Boston")}),
    ("Our new hire is based in Chicago.",
     {("LOCATION", "Chicago")}),

    # --- ORG (NER) ---
    ("She previously worked at Amazon.",
     {("ORG", "Amazon")}),
    ("The contract was signed with Acme Corp.",
     {("ORG", "Acme Corp")}),

    # --- Combined / realistic multi-entity sentences ---
    ("Contact Jane Doe at jane@acme.io or 312-555-8890 about ticket #4471.",
     {("PERSON", "Jane Doe"), ("EMAIL", "jane@acme.io"), ("PHONE", "312-555-8890")}),
    ("Customer Maria Lopez (maria.lopez@mail.com) called from Seattle.",
     {("PERSON", "Maria Lopez"), ("EMAIL", "maria.lopez@mail.com"), ("LOCATION", "Seattle")}),
    ("Employee John Carter, SSN 456-78-9012, works in the Dallas office.",
     {("PERSON", "John Carter"), ("SSN", "456-78-9012"), ("LOCATION", "Dallas")}),

    # --- Negative cases: NO PII should be found (false-positive check) ---
    ("The quarterly report shows a 12% increase in revenue.", set()),
    ("Please review the attached document before Friday's meeting.", set()),
    ("The weather today is sunny with a high of 75 degrees.", set()),
    ("Our next sprint planning session starts Monday morning.", set()),
    ("The API returned a 200 status code as expected.", set()),

    # --- Edge cases: numbers that look like PII but aren't valid ---
    ("The invoice total came to 1234 5678 9012 3456 dollars.",  # fails Luhn
     set()),
    ("Order number 12-34-5678 was processed successfully.",  # not SSN-shaped
     set()),

    # --- Mixed structured + unstructured in one sentence ---
    ("Dr. Sarah Kim's office number is 212-555-0134, email skim@hospital.org.",
     {("PERSON", "Sarah Kim"), ("PHONE", "212-555-0134"), ("EMAIL", "skim@hospital.org")}),
    ("Server 172.16.0.5 in the London datacenter went offline.",
     {("IP_ADDRESS", "172.16.0.5"), ("LOCATION", "London")}),
]
