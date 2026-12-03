"""Fictional calls and deals. No real company or customer information."""
CASES = {
    'Discovery — six signals': '''Sales rep: What matters for your evaluation?
Customer: We want to run a pilot with our sales team.
Customer: Our main concern is the implementation timeline.
Customer: We are also evaluating Example CRM.
Customer: We plan to decide by January 2027.
Customer: The next step is a technical workshop with our operations team.
Customer: Our budget is BRL 50000 for the pilot.
Sales rep: Thanks. I will coordinate the workshop.''',
    'Follow-up — partial information': '''Sales rep: How has the evaluation progressed?
Customer: Our blocker is the finance team's approval.
Customer: We plan to decide by March 2027.
Customer: The next step is a call with the finance director.
Sales rep: Understood.''',
    'No explicit evidence': '''Sales rep: I think your budget may be BRL 100000.
Customer: We are still discussing this internally.
Sales rep: Perhaps you will decide by Friday.''',
}
INITIAL = {'decision_timeline': 'Not yet confirmed', 'next_steps': 'Initial discovery', 'qualification_details': 'Not yet qualified'}
