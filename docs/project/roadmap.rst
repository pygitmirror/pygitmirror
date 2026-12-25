Roadmap
=======

The work which is open, in the order it will be done. This page is the
list of record: an item which is done is removed from it and goes to the
:doc:`changelog`; work which is found or put off is added here.

The rule for all of it: **one thing at a time, finished and verified
before the next.**

Now: the first version
----------------------

The first version copies between plain git servers, Gitea or Forgejo, Gogs,
and GitLab, in any combination. Each was run against a real server with
tokens; the copies between Gitea, Forgejo and Gogs servers are repeated on
every pull request, and those with GitLab every week. It is released, with the image in the
GitHub registry. What is still missing from it:

* **Syncs to GitLab.** GitLab protects the default branch of a new
  project, and refuses a sync which rewrites it. The failure now says
  which setting to change; decide whether a sync may change it itself.
* **The image on Docker Hub**, where people look for images and where
  pulls are counted. It needs an account and a token of the maintainer.

Next: the page, a little further
--------------------------------

* **Lists behind a proxy.** A server which names itself by another address
  than the one the user gave links to its next page there, and the list of
  an owner with more than one page is refused. The path could be asked at
  the given address instead.
* **Private repositories of a Gogs organization**: find out whether the list
  leaves them out, and ask for the organization if it does.
* **The user name for git on Bitbucket.** An API token may need another one
  for git than for the API; one setting serves both.
* **Answers which are not JSON**, such as the login page of a proxy, end in a
  traceback of the command instead of advice.
* **Stop on Windows** ends git only, not the programs it started.
* **Show a wait for a limit in the page.** The wait of up to five minutes
  is in the log only; the page shows the job as running.
* **Progress in the command**, as the page has it.
* **Sizes of a GitLab group.** The list of a group's projects has no sizes,
  so the page says they are unknown; asking for each project gives them.

Then: the hosts, one by one
---------------------------

Each host follows the steps in the instructions for contributors: study
how other tools handle it, implement, verify against the real service as
source and as destination, and only then offer it in the page. In this
order:

1. **GitHub**, which is in the library and waits for verification
2. **Bitbucket Cloud**, likewise
3. **gitlab.com, gitea.com and Codeberg with a token**, the public servers
   of hosts which are verified on servers of our own. Reading gitea.com and
   Codeberg is verified; writing needs an account on each.
4. **Bitbucket Data Center**, which has an API of its own
5. **Azure DevOps**
6. **Gitee**
7. **OneDev**
8. **SourceHut**
9. **AWS CodeCommit**

More to copy, once the hosts are stable
---------------------------------------

Code first, everything else after it, and again one host at a time.

* **Git LFS files.** The pointers are copied and the files are not, which
  leaves a destination broken for repositories which use LFS.
* **Wikis.** A wiki is a second git repository on every host.
* **Topics, the home page, and whether issues are enabled.**
* **Issues**, one pair of hosts at a time, starting with Gitea to Gitea.
  Each host has its own model of labels, milestones, authors and dates;
  an issue copied by a token is written by the owner of the token.
  Decide first what is kept and what is said about the rest.
* **Pull requests**, after issues, in the same way. They refer to
  branches and commits, which must be there first.
* **Releases and their files.**

Storage
-------

* **Local copies in cloud storage**: S3 first, then Google Cloud Storage
  and Azure Blob Storage, so that a container without a large disk can
  keep its copies and sync quickly. A bare repository is many small files
  which git must read locally, so this means packing a copy into one
  object after a job and unpacking it before the next, not mounting a
  bucket. It needs a decision on the dependency, since the package has
  none.
* **A limit on the space of the copies**, deleting the least recently used.

Scheduling
----------

* **Sync on a schedule from the page.** Today a schedule is ``cron`` and
  the command. In the page it needs stored tokens, which needs a decision
  on how they are encrypted and where the key is.
* **Sync when the source changes**, through a webhook.

Not planned
-----------

* A hosted service with accounts. The package is a tool one person runs.
* Copying in both directions at once. A sync has a source and a
  destination.
* Deleting repositories.

Project
-------

* **A page titled with the version on Read the Docs**, by activating the
  tags there.
