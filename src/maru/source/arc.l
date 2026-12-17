;;; arc.l — dlm 0.0470: Arc 스타일 리스트 결합자 (코어 문법만 사용; 부트스트랩 경계 유지).
;;; reader 설탕 [...] 는 evaluator/reader.l 이 담당하고, 이 파일은 함수 라이브러리다.
(define-function arc-keep (f xs)
  (if (not (pair? xs)) ()
      (if (f (car xs)) (cons (car xs) (arc-keep f (cdr xs))) (arc-keep f (cdr xs)))))
(define-function arc-rem (f xs)
  (if (not (pair? xs)) ()
      (if (f (car xs)) (arc-rem f (cdr xs)) (cons (car xs) (arc-rem f (cdr xs))))))
(define-function arc-some (f xs)
  (if (not (pair? xs)) false
      (if (f (car xs)) (car xs) (arc-some f (cdr xs)))))
(define-function arc-all (f xs)
  (if (not (pair? xs)) true
      (if (f (car xs)) (arc-all f (cdr xs)) false)))
(define-function arc-accum (f xs)
  (if (not (pair? xs)) ()
      (if (f (car xs)) (cons (car xs) (arc-accum f (cdr xs))) (arc-accum f (cdr xs)))))
(define-function arc-compose (f g) (lambda (x) (f (g x))))
(define-function arc-complement (f) (lambda (x) (not (f x))))
(define-function arc-dedup (xs)
  (if (not (pair? xs)) ()
      (cons (car xs) (arc-dedup (arc-rem (lambda (y) (equal y (car xs))) (cdr xs))))))

;;; --- dlm 0.0471: Arc 표면 확장 (define-form 은 런타임 load 시점에 전개된다) ---
(define-function arc-append (xs ys)
  (if (not (pair? xs)) ys (cons (car xs) (arc-append (cdr xs) ys))))
(define-function arcm (f xs)
  (if (not (pair? xs)) () (arc-append (f (car xs)) (arcm f (cdr xs)))))
(define-function arc-mappend (f xs) (arcm f xs))
(define-function arc-begin (body)
  (if (not (pair? (cdr body))) (car body) (cons (string->symbol "begin") body)))

(define-form fn (params . body) `(,(string->symbol "lambda") ,params ,(arc-begin body)))
(define-form def (sig . body)
  `(,(string->symbol "define-function") ,(car sig) ,(cdr sig) ,(arc-begin body)))
(define-form mac (name params . body)
  `(,(string->symbol "define-form") ,name ,params ,@body))
(define-form with (bindings . body)
  `(,(string->symbol "let") ,bindings ,(arc-begin body)))
;;; aif/awhen 은 코어 control-structures.l 정의를 그대로 쓴다 (여기서 재정의하지 않음:
;;; 코어 aif 는 (let (it) (set it test) ...) 로 test 안의 set it 을 허용한다).

;;; --- 0488: Arc 이름 그대로(무접두) 별칭 ---
;;; 0486 실측: Maru 코어 예약어 평균 7.9자 vs Arc 3.8자. 결합자만 `arc-` 접두어 때문에 Arc보다 길었다.
;;; 코어·DLM 전체에서 keep/rem/some/all/dedup/mappend 는 미정의(충돌 없음)임을 확인하고 별칭을 둔다.
(define-function keep (f xs) (arc-keep f xs))
(define-function rem (f xs) (arc-rem f xs))
(define-function some (f xs) (arc-some f xs))
(define-function all (f xs) (arc-all f xs))
(define-function dedup (xs) (arc-dedup xs))
(define-function mappend (f xs) (arc-mappend f xs))
