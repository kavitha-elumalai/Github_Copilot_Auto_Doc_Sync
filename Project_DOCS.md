# Project Documentation

## Project Overview

- Project name: github\-copilot\-auto\-doc\-sync
- Version: 0\.1\.0
- Description: Generate repository documentation from Python and Robot Framework projects\.

## Project Metadata

### Dependencies
- langdetect==1\.0\.9
- setuptools==80\.9\.0
- typer==0\.29\.3

### Environment Variables
- Not Found

### API Routes
- Not Found

### Functions and Keywords
- cli\_callback
- close
- commit\_timestamp
- empty\_result
- extract\_configuration\_comments
- extract\_env\_file
- extract\_from\_comment\_lines
- extract\_python\_comments
- extract\_robot\_comments
- generate
- is\_binary\_file
- is\_supported\_file
- is\_temporary
- local\_head
- main
- normalize\_dependency
- parse
- parse\_file
- read
- read\_text\_limited
- redact
- render
- repository\_root
- resolve
- resolve\_existing\_language
- resolve\_language
- resolve\_local\_reference
- resolve\_reference
- sanitize\_metadata\_text
- scan\_repository
- snapshot\_local
- snapshot\_remote
- test\_alternate\_environment\_filenames\_are\_supported
- test\_binary\_python\_source\_is\_unsupported
- test\_branch\_resolution\_uses\_read\_only\_api\_and\_protected\_auth\_header
- test\_cli\_generates\_document\_from\_current\_workspace\_snapshot
- test\_cli\_generates\_safe\_deterministic\_python\_and\_robot\_document
- test\_cli\_reports\_exact\_error\_for\_empty\_repository
- test\_collection\_items\_are\_markdown\_escaped
- test\_comment\_extraction\_finds\_assignments\_and\_environment\_lookups
- test\_credential\_provider\_rejects\_header\_control\_characters
- test\_dependency\_normalization\_never\_retains\_arbitrary\_urls
- test\_empty\_non\_git\_working\_tree\_is\_valid\_input
- test\_env\_file\_returns\_only\_sorted\_variable\_names
- test\_environment\_file\_over\_the\_input\_limit\_fails\_with\_path
- test\_error\_handler\_redacts\_messages\_and\_context
- test\_error\_handler\_suppresses\_details\_when\_redaction\_fails
- test\_error\_handler\_writes\_json\_and\_returns\_input\_error\_exit\_code
- test\_existing\_language\_returns\_none\_for\_short\_or\_ambiguous\_documents
- test\_existing\_language\_uses\_documentation\_precedence
- test\_existing\_markdown\_language\_detection
- test\_fixed\_clock\_renders\_ist\_and\_normalized\_fields
- test\_git\_errors\_redact\_tokens\_and\_encoded\_credentials
- test\_git\_remote\_snapshot\_fetches\_sha\_without\_checkout
- test\_git\_remote\_snapshot\_persists\_to\_explicit\_workspace
- test\_git\_remote\_snapshot\_refuses\_existing\_workspace
- test\_github\_resolution\_requires\_persistent\_workspace
- test\_github\_resolution\_uses\_validated\_head\_origin\_and\_protected\_token
- test\_invalid\_clock\_value\_is\_typed\_generation\_error
- test\_invalid\_credentials\_are\_not\_retried
- test\_invalid\_local\_path\_reports\_input\_error
- test\_invalid\_local\_reference\_reports\_reference\_error
- test\_invalid\_pull\_request\_reference\_is\_rejected\_before\_api\_call
- test\_invalid\_python\_comment\_syntax\_reports\_safe\_parse\_error
- test\_invalid\_python\_syntax\_reports\_safe\_file\_error
- test\_local\_branch\_resolution\_exports\_immutable\_snapshot
- test\_local\_commit\_reference\_resolves\_to\_snapshot
- test\_local\_pull\_request\_reference\_is\_rejected
- test\_missing\_branch\_is\_a\_reference\_resolution\_error
- test\_missing\_environment\_file\_returns\_no\_names
- test\_missing\_python\_file\_returns\_empty\_result
- test\_missing\_robot\_file\_returns\_empty\_result
- test\_missing\_text\_uses\_not\_found
- test\_oversized\_github\_metadata\_response\_is\_rejected
- test\_project\_metadata\_normalizes\_collection\_fields\_deterministically
- test\_project\_metadata\_uses\_not\_found\_for\_missing\_fields
- test\_public\_functions\_and\_async\_functions\_are\_sorted
- test\_pull\_request\_head\_resolves\_to\_immutable\_sha
- test\_python\_comment\_extraction\_ignores\_non\_comment\_strings
- test\_python\_parser\_rejects\_non\_path\_input
- test\_python\_source\_over\_limit\_reports\_resource\_error
- test\_rate\_limit\_retries\_at\_most\_three\_times
- test\_redacts\_basic\_authorization\_credentials
- test\_redacts\_known\_values\_and\_sensitive\_assignments
- test\_redacts\_non\_github\_bearer\_tokens\_in\_authorization\_headers
- test\_redacts\_url\_credentials\_and\_private\_key\_blocks
- test\_remote\_url\_with\_embedded\_credentials\_is\_rejected
- test\_renderer\_provides\_one\_selected\_language
- test\_repository\_input\_requires\_a\_reference\_for\_named\_revisions
- test\_retry\_after\_beyond\_deadline\_fails\_without\_sleeping
- test\_retry\_after\_is\_honored\_for\_rate\_limited\_request
- test\_robot\_binary\_source\_is\_unsupported
- test\_robot\_comment\_extraction\_finds\_environment\_references
- test\_robot\_invalid\_utf8\_reports\_safe\_parse\_error
- test\_robot\_keywords\_test\_cases\_variables\_and\_metadata\_are\_sorted
- test\_robot\_parser\_rejects\_non\_path\_input
- test\_robot\_source\_over\_limit\_reports\_resource\_error
- test\_safe\_metadata\_text\_is\_preserved
- test\_scanner\_includes\_supported\_metadata\_files
- test\_scanner\_rejects\_binary\_configuration\_file
- test\_scanner\_rejects\_oversized\_configuration\_file
- test\_scanner\_reports\_inaccessible\_subdirectory
- test\_sensitive\_metadata\_scalars\_are\_excluded
- test\_static\_route\_decorators\_are\_collected\_and\_dynamic\_routes\_skipped
- test\_sync\_error\_string\_does\_not\_expose\_raw\_detail
- test\_transient\_server\_failure\_is\_retried
- test\_unavailable\_private\_repository\_is\_access\_denied
- test\_unreadable\_environment\_file\_has\_typed\_path\_error
- test\_unsupported\_language\_is\_typed\_language\_error
- test\_unsupported\_value\_fails\_without\_stringifying\_it
- test\_workflow\_persists\_github\_output\_into\_requested\_workspace
- test\_workflow\_requires\_language\_if\_no\_document\_language\_is\_identified
- test\_workflow\_sanitizes\_dependencies\_and\_reports\_present\_config\_files
- test\_working\_tree\_reference\_cannot\_include\_a\_revision
- test\_working\_tree\_resolution\_uses\_local\_root\_without\_copying
- test\_writer\_overwrites\_document\_without\_changing\_sources
- test\_writer\_preserves\_previous\_document\_after\_replacement\_failure
- test\_writer\_rejects\_document\_symlink
- to\_document\_fields
- to\_json
- to\_payload
- token\_for\_git
- write

### Directory Structure
- \.githooks
- \.github
- \.github/prompts
- \.github/workflows
- src
- src/docs\_sync
- src/docs\_sync/parsers
- src/docs\_sync/renderer
- src/docs\_sync/resolver
- src/docs\_sync/security
- src/github\_copilot\_auto\_doc\_sync\.egg\-info
- tests
- tests/e2e
- tests/unit
- tests/unit/resolver
- tests/unit/security

### Configuration Files
- pyproject\.toml

### Configuration Metadata
- pyproject\.toml

## Synchronization

- Last synchronized: 2026-12-03 14:58:32 IST
