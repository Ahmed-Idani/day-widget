from day.scenes.pen import Places, SALT
PLACES = Places(*((f"p{i}", lambda p: p.bar(3, 0, 20, 12, SALT)) for i in range(20)))
