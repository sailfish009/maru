define ptr @"m_platform/flush-streams.code"() {
entry:
	%r1 = inttoptr i64 0 to ptr
	ret ptr %r1
}

@alias_base = alias ptr (), ptr @"m_platform/flush-streams.code"
@alias_mid = alias ptr (), ptr @alias_base
define ptr @call_alias() {
entry:
  %r = call ptr @alias_mid()
  ret ptr %r
}
