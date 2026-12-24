def test_baseline_category(db_connection) -> None:
    with db_connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")
        cursor.execute(
            "SELECT category_id, category_name FROM categories "
            "WHERE category_id = %s",
            (1,),
        )
        result = cursor.fetchone()

    assert result == (1, "Beverages"), f"Unexpected category 1: {result!r}"
