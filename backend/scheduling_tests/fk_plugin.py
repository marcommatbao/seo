def pytest_collection_modifyitems(items):
    # Existing isolated suite does not register the users FK now used by reviews.
    import app.models.auth
