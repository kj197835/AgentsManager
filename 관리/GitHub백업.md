# GitHub 백업

사용자가 푸시를 요청할 때와 매월 15일에 D:\Agents의 세부 폴더까지 확인한다. 대상은 git@github.com:kj197835/AgentsManager.git 의 main 브랜치다. 외부 참조인 D:\Ableton과 기기별 자동화 설정은 별도 관리한다.

1. 저장소 루트, 브랜치 및 origin의 읽기·쓰기 주소를 확인한다. 원격을 fetch하고 이력이 갈라지거나 원격이 앞서면 강제 푸시하지 않고 차이를 보고한다.
2. 신규·수정·삭제 및 무시된 파일을 확인한다. 자격 증명, 고객 비공개 자료, 의도 불명의 대량 삭제를 포함하지 않는다. 필요한 빈 폴더는 .gitkeep으로 보존한다.
3. 검토한 변경 사항만 날짜와 요약을 붙여 커밋한다. 변경이 없으면 빈 커밋을 만들지 않는다. 미전송 커밋도 확인하고 git push origin main으로 전송한다.
4. git rev-parse HEAD와 git ls-remote origin refs/heads/main을 대조한다. 남은 변경, 제외한 항목과 실패 사유를 보고한다.

복구 시 새 폴더에 git clone git@github.com:kj197835/AgentsManager.git Agents-Restore 로 복제하고 원하는 시점의 커밋과 파일을 확인한 후 필요한 자료를 복원한다.
