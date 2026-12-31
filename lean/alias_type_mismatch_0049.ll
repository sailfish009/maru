define ptr @"m_platform/flush-streams.code"() {
entry:
	%r1 = inttoptr i64 0 to ptr
	ret ptr %r1
}

@bad_alias = alias ptr (ptr), ptr @"m_platform/flush-streams.code"
