#!/usr/bin/env python3
"""Legacy CLI alias. Choices, GUI and old event redirects now compile together."""
if __package__:
    from .generate_special_project_choice_events import main
else:
    from generate_special_project_choice_events import main


if __name__ == "__main__":
    main()
